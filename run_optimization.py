#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Parameter Optimization System
Sistema de optimización de parámetros con Grid Search paralelo

Optimiza automáticamente los parámetros de la estrategia SMC
para maximizar profit y minimizar drawdown.

Uso:
    python run_optimization.py

Características:
- Multiprocessing: Ejecuta múltiples backtests en paralelo
- Grid Search: Prueba todas las combinaciones de parámetros
- Scoring: Métrica de calidad = (Return * WinRate) / MaxDrawdown
- Filtering: Descarta configuraciones con DrawDown > 20%
- Output: Guarda resultados en CSV y mejor configuración en JSON

Autor: Claude AI
Fecha: 2025-11-23
"""

import os
import sys
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Tuple, Optional
from concurrent.futures import ProcessPoolExecutor, as_completed
from itertools import product
import pandas as pd
import numpy as np

# Agregar path para imports
sys.path.insert(0, os.path.dirname(__file__))

from utils.backtester import BacktestEngine, BacktestResult
from strategies.smc_strategy import SMCStrategy
from core.confluence_engine import StrategySignal


# ========== CONFIGURACIÓN DE OPTIMIZACIÓN ==========

# Grid de parámetros a probar
PARAM_GRID = {
    'risk_reward': [1.5, 2.0, 2.5, 3.0],
    'vsa_vol_threshold': [1.5, 2.0, 2.5],
    'vsa_spread_threshold': [0.7, 0.8, 0.9],
    'sl_atr_multiplier': [1.0, 1.5, 2.0],
    'swing_length': [8, 10, 12],
    'fvg_threshold': [0.0005, 0.001, 0.0015]
}

# Configuración de backtesting
BACKTEST_CONFIG = {
    'symbol': 'BTCUSDT',
    'timeframe': '5m',
    'days_back': 30,  # Últimos 30 días
    'initial_capital': 10000.0
}

# Límites de calidad
MAX_DRAWDOWN_THRESHOLD = 20.0  # Descartar si DD > 20%
MIN_TRADES = 10  # Mínimo de trades para considerar válido

# Paths de salida
OUTPUT_DIR = "optimization_results"
RESULTS_CSV = os.path.join(OUTPUT_DIR, "optimization_results.csv")
BEST_PARAMS_JSON = os.path.join(OUTPUT_DIR, "best_params.json")

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("Optimizer")


# ========== FUNCIONES DE OPTIMIZACIÓN ==========

def calculate_quality_score(result: BacktestResult) -> float:
    """
    Calcula score de calidad de una configuración

    Formula: Score = (Total Return % * Win Rate %) / Max Drawdown %

    Penalizaciones:
    - Max Drawdown > 20%: score = 0
    - Trades < 10: score * 0.5
    - Profit Factor < 1.0: score * 0.5

    Args:
        result: Resultado del backtest

    Returns:
        Score de calidad (mayor = mejor)
    """
    # Filtro 1: Max Drawdown inaceptable
    if result.max_drawdown_pct > MAX_DRAWDOWN_THRESHOLD:
        return 0.0

    # Filtro 2: Muy pocos trades
    if result.total_trades < MIN_TRADES:
        return 0.0

    # Filtro 3: Perdedor neto
    if result.total_pnl_pct <= 0:
        return 0.0

    # Calcular score base
    # Evitar división por cero
    max_dd = max(result.max_drawdown_pct, 0.1)

    score = (result.total_pnl_pct * result.win_rate) / max_dd

    # Penalizaciones adicionales
    if result.total_trades < 20:
        score *= 0.8  # Penalizar si hay pocas muestras

    if result.profit_factor < 1.0:
        score *= 0.5  # Penalizar si profit factor negativo

    if result.sharpe_ratio < 0:
        score *= 0.7  # Penalizar si sharpe negativo

    return max(0.0, score)


def generate_synthetic_data(days: int = 30, timeframe: str = '5m') -> pd.DataFrame:
    """
    Genera datos sintéticos para testing

    En producción, esto debería reemplazarse con datos reales de Binance

    Args:
        days: Días de datos a generar
        timeframe: Timeframe (5m, 15m, 1h, etc.)

    Returns:
        DataFrame con OHLCV sintético
    """
    # Calcular número de velas según timeframe
    minutes_per_candle = {
        '1m': 1, '3m': 3, '5m': 5, '15m': 15,
        '30m': 30, '1h': 60, '2h': 120, '4h': 240
    }.get(timeframe, 5)

    num_candles = (days * 24 * 60) // minutes_per_candle

    # Generar timestamps
    end_time = datetime.now()
    start_time = end_time - timedelta(days=days)

    timestamps = pd.date_range(start=start_time, end=end_time, periods=num_candles)

    # Generar precios con random walk realista
    base_price = 50000.0  # BTC base price
    volatility = 0.02  # 2% volatility

    # Random walk con drift
    returns = np.random.normal(0.0001, volatility, num_candles)
    prices = base_price * np.exp(np.cumsum(returns))

    # Generar OHLC
    data = {
        'timestamp': timestamps,
        'open': prices,
        'high': prices * (1 + np.abs(np.random.normal(0, 0.005, num_candles))),
        'low': prices * (1 - np.abs(np.random.normal(0, 0.005, num_candles))),
        'close': prices,
        'volume': np.random.uniform(100, 1000, num_candles)
    }

    df = pd.DataFrame(data)

    # Asegurar que high >= low
    df['high'] = df[['open', 'close', 'high']].max(axis=1)
    df['low'] = df[['open', 'close', 'low']].min(axis=1)

    return df


def run_single_backtest(params: Dict) -> Optional[Dict]:
    """
    Ejecuta un backtest con una configuración específica

    Esta función se ejecuta en un proceso separado (multiprocessing)

    Args:
        params: Diccionario con parámetros de configuración

    Returns:
        Dict con resultados o None si falla
    """
    try:
        # Extraer parámetros
        config_id = params['id']
        strategy_params = params['strategy_params']

        # Crear estrategia con parámetros específicos
        strategy = SMCStrategy(
            swing_length=strategy_params['swing_length'],
            fvg_threshold=strategy_params['fvg_threshold'],
            enable_vsa=True,
            enable_kaufman_filter=True,
            risk_reward_ratio=strategy_params['risk_reward'],
            sl_atr_multiplier=strategy_params['sl_atr_multiplier'],
            vsa_vol_threshold=strategy_params['vsa_vol_threshold'],
            vsa_spread_threshold=strategy_params['vsa_spread_threshold']
        )

        # Generar datos sintéticos (reemplazar con datos reales en producción)
        df = generate_synthetic_data(
            days=BACKTEST_CONFIG['days_back'],
            timeframe=BACKTEST_CONFIG['timeframe']
        )

        # Crear motor de backtesting
        engine = BacktestEngine(
            initial_capital=BACKTEST_CONFIG['initial_capital'],
            maker_fee=0.0002,
            taker_fee=0.0004,
            slippage_pct=0.0001,
            use_regime_filter=False  # Desactivar para speed
        )

        # Función adaptadora para la estrategia
        def strategy_analyzer(historical_df, current_price):
            """Adaptador para usar SMCStrategy con BacktestEngine"""
            try:
                # Obtener arrays necesarios
                closes = historical_df['close'].values
                highs = historical_df['high'].values
                lows = historical_df['low'].values
                opens = historical_df['open'].values
                volumes = historical_df['volume'].values if 'volume' in historical_df.columns else None

                # Analizar
                signal = strategy.analyze(
                    closes=closes,
                    highs=highs,
                    lows=lows,
                    opens=opens,
                    volumes=volumes
                )

                return {
                    'signal': signal.signal,
                    'confidence': signal.confidence,
                    'reasons': signal.reasons
                }
            except Exception as e:
                return {'signal': 0, 'confidence': 0.0, 'reasons': [str(e)]}

        # Ejecutar backtest
        result = engine.run_backtest(
            df=df,
            strategy_analyzer=strategy_analyzer,
            symbol=BACKTEST_CONFIG['symbol'],
            timeframe=BACKTEST_CONFIG['timeframe'],
            strategy_name=f"SMC_{config_id}"
        )

        # Calcular score de calidad
        quality_score = calculate_quality_score(result)

        # Retornar resultados
        return {
            'config_id': config_id,
            'params': strategy_params,
            'total_return_pct': result.total_pnl_pct,
            'total_return_usd': result.total_pnl_usdt,
            'win_rate': result.win_rate,
            'profit_factor': result.profit_factor,
            'max_drawdown_pct': result.max_drawdown_pct,
            'max_drawdown_usd': result.max_drawdown,
            'total_trades': result.total_trades,
            'sharpe_ratio': result.sharpe_ratio,
            'sortino_ratio': result.sortino_ratio,
            'quality_score': quality_score
        }

    except Exception as e:
        logger.error(f"Error in backtest {params['id']}: {e}")
        return None


def run_optimization(max_workers: Optional[int] = None) -> pd.DataFrame:
    """
    Ejecuta optimización completa con Grid Search paralelo

    Args:
        max_workers: Número de workers (default: CPU count)

    Returns:
        DataFrame con todos los resultados
    """
    logger.info("=" * 70)
    logger.info("PARAMETER OPTIMIZATION - GRID SEARCH")
    logger.info("=" * 70)

    # Generar todas las combinaciones de parámetros
    param_names = list(PARAM_GRID.keys())
    param_values = list(PARAM_GRID.values())

    combinations = list(product(*param_values))
    total_combinations = len(combinations)

    logger.info(f"\nParameter Grid:")
    for name, values in PARAM_GRID.items():
        logger.info(f"  {name}: {values}")

    logger.info(f"\nTotal combinations to test: {total_combinations}")
    logger.info(f"Estimated time: ~{total_combinations * 2 / (max_workers or os.cpu_count())} seconds\n")

    # Crear directorio de salida
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    # Preparar tareas
    tasks = []
    for idx, combo in enumerate(combinations, 1):
        params_dict = dict(zip(param_names, combo))

        task = {
            'id': idx,
            'strategy_params': params_dict
        }
        tasks.append(task)

    # Ejecutar backtests en paralelo
    results = []

    logger.info("Starting parallel backtests...")
    logger.info(f"Using {max_workers or os.cpu_count()} workers\n")

    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        # Submit todas las tareas
        futures = {executor.submit(run_single_backtest, task): task for task in tasks}

        # Procesar resultados conforme completan
        completed = 0
        for future in as_completed(futures):
            completed += 1

            try:
                result = future.result()

                if result is not None:
                    results.append(result)

                    # Progress bar
                    if completed % 10 == 0 or completed == total_combinations:
                        progress = (completed / total_combinations) * 100
                        logger.info(f"Progress: {completed}/{total_combinations} ({progress:.1f}%)")

            except Exception as e:
                logger.error(f"Task failed: {e}")

    # Convertir a DataFrame
    if not results:
        logger.error("No valid results! Check your parameters.")
        return pd.DataFrame()

    df_results = pd.DataFrame(results)

    # Ordenar por quality_score descendente
    df_results = df_results.sort_values('quality_score', ascending=False).reset_index(drop=True)

    logger.info(f"\n✅ Optimization complete! Valid results: {len(df_results)}/{total_combinations}")

    return df_results


def save_results(df_results: pd.DataFrame):
    """
    Guarda resultados en CSV y mejor configuración en JSON

    Args:
        df_results: DataFrame con resultados ordenados
    """
    if df_results.empty:
        logger.warning("No results to save!")
        return

    # Guardar CSV completo
    df_results.to_csv(RESULTS_CSV, index=False)
    logger.info(f"\n💾 Full results saved to: {RESULTS_CSV}")

    # Guardar mejor configuración en JSON
    best_result = df_results.iloc[0]

    best_config = {
        'optimization_date': datetime.now().isoformat(),
        'quality_score': float(best_result['quality_score']),
        'performance': {
            'total_return_pct': float(best_result['total_return_pct']),
            'win_rate': float(best_result['win_rate']),
            'profit_factor': float(best_result['profit_factor']),
            'max_drawdown_pct': float(best_result['max_drawdown_pct']),
            'total_trades': int(best_result['total_trades']),
            'sharpe_ratio': float(best_result['sharpe_ratio'])
        },
        'parameters': best_result['params']
    }

    with open(BEST_PARAMS_JSON, 'w') as f:
        json.dump(best_config, f, indent=2)

    logger.info(f"🏆 Best parameters saved to: {BEST_PARAMS_JSON}")


def print_top_results(df_results: pd.DataFrame, top_n: int = 5):
    """
    Imprime tabla con las mejores configuraciones

    Args:
        df_results: DataFrame con resultados
        top_n: Número de resultados a mostrar
    """
    if df_results.empty:
        logger.warning("No results to display!")
        return

    # Intentar importar tabulate para tabla bonita
    try:
        from tabulate import tabulate
        use_tabulate = True
    except ImportError:
        use_tabulate = False
        logger.warning("Install 'tabulate' for better output: pip install tabulate")

    print("\n" + "=" * 100)
    print(f"TOP {top_n} CONFIGURATIONS")
    print("=" * 100)

    # Seleccionar top N
    top_results = df_results.head(top_n)

    # Preparar datos para tabla
    table_data = []
    for idx, row in top_results.iterrows():
        table_data.append([
            idx + 1,
            f"{row['total_return_pct']:.2f}%",
            f"{row['win_rate']:.1f}%",
            f"{row['profit_factor']:.2f}",
            f"{row['max_drawdown_pct']:.2f}%",
            int(row['total_trades']),
            f"{row['sharpe_ratio']:.2f}",
            f"{row['quality_score']:.2f}"
        ])

    headers = ["Rank", "Return %", "Win Rate", "PF", "MaxDD %", "Trades", "Sharpe", "Score"]

    if use_tabulate:
        print(tabulate(table_data, headers=headers, tablefmt="grid"))
    else:
        # Fallback: print simple
        print(" | ".join(headers))
        print("-" * 100)
        for row in table_data:
            print(" | ".join(str(x) for x in row))

    # Mostrar parámetros de la mejor configuración
    print("\n" + "=" * 100)
    print("BEST CONFIGURATION PARAMETERS")
    print("=" * 100)

    best_params = top_results.iloc[0]['params']
    for param, value in best_params.items():
        print(f"  {param}: {value}")

    print("\n" + "=" * 100)


# ========== MAIN ==========

def main():
    """Función principal"""

    logger.info("🚀 Starting Parameter Optimization System\n")

    # Ejecutar optimización
    df_results = run_optimization(max_workers=None)  # None = usar todos los cores

    if df_results.empty:
        logger.error("❌ Optimization failed! No valid results.")
        return 1

    # Guardar resultados
    save_results(df_results)

    # Mostrar top resultados
    print_top_results(df_results, top_n=5)

    logger.info("\n✅ Optimization completed successfully!")
    logger.info(f"📁 Results saved to: {OUTPUT_DIR}/")

    return 0


if __name__ == "__main__":
    try:
        exit_code = main()
        sys.exit(exit_code)
    except KeyboardInterrupt:
        logger.warning("\n⚠️  Optimization interrupted by user")
        sys.exit(1)
    except Exception as e:
        logger.error(f"\n❌ Fatal error: {e}", exc_info=True)
        sys.exit(1)
