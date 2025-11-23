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
import time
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
    'days_back': 7,  # <--- MODIFICADO: Reducido de 30 a 7 para evitar freeze
    'initial_capital': 10000.0
}

# Límites de calidad
MAX_DRAWDOWN_THRESHOLD = 20.0  # Descartar si DD > 20%
MIN_TRADES = 10  # Mínimo de trades para considerar válido

# Paths de salida
OUTPUT_DIR = "optimization_results"
RESULTS_CSV = os.path.join(OUTPUT_DIR, "optimization_results.csv")
BEST_PARAMS_JSON = os.path.join(OUTPUT_DIR, "best_params.json")

# Paths de caché
CACHE_DIR = "data/cache"
CACHE_FILE = os.path.join(CACHE_DIR, "BTCUSDT_5m_optimization.csv")
CACHE_MAX_AGE_HOURS = 4  # Renovar caché cada 4 horas

# Logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger("Optimizer")


# ========== DATA LOADING CON CACHÉ ==========

def get_real_data(
    symbol: str = 'BTCUSDT',
    timeframe: str = '5m',
    days: int = 90,
    use_cache: bool = True
) -> Tuple[pd.DataFrame, Dict]:
    """
    Obtiene datos reales de Binance con sistema de caché inteligente

    Flujo:
    1. Si existe caché válido (< 4 horas): cargar del CSV
    2. Si no existe o está desactualizado: descargar de Binance y cachear

    Args:
        symbol: Par de trading (ej. 'BTCUSDT')
        timeframe: Timeframe (ej. '5m')
        days: Días históricos a cargar
        use_cache: Si True, usar caché (si está disponible)

    Returns:
        Tuple (DataFrame con OHLCV, Dict con metadatos)
    """
    logger.info("=" * 70)
    logger.info("DATA LOADER - Real Market Data")
    logger.info("=" * 70)

    # Metadatos del dataset
    metadata = {
        'symbol': symbol,
        'timeframe': timeframe,
        'days_requested': days,
        'source': 'unknown',
        'load_time': datetime.now().isoformat()
    }

    # Crear directorio de caché si no existe
    os.makedirs(CACHE_DIR, exist_ok=True)

    # Verificar si existe caché válido
    cache_valid = False
    if use_cache and os.path.exists(CACHE_FILE):
        # Verificar edad del caché
        cache_age_seconds = time.time() - os.path.getmtime(CACHE_FILE)
        cache_age_hours = cache_age_seconds / 3600

        if cache_age_hours < CACHE_MAX_AGE_HOURS:
            cache_valid = True
            logger.info(f"\n✅ Cache found and valid (age: {cache_age_hours:.1f} hours)")
            logger.info(f"   Loading from: {CACHE_FILE}")

            try:
                df = pd.read_csv(CACHE_FILE)
                df['timestamp'] = pd.to_datetime(df['timestamp'])

                logger.info(f"   Loaded {len(df)} candles from cache")

                metadata['source'] = 'cache'
                metadata['cache_age_hours'] = cache_age_hours
                metadata['data_start'] = df['timestamp'].iloc[0].isoformat()
                metadata['data_end'] = df['timestamp'].iloc[-1].isoformat()

                return df, metadata

            except Exception as e:
                logger.warning(f"⚠️  Cache load failed: {e}")
                logger.info("   Falling back to Binance download...")
                cache_valid = False
        else:
            logger.info(f"\n⏰ Cache expired (age: {cache_age_hours:.1f} hours > {CACHE_MAX_AGE_HOURS} hours)")
            logger.info("   Downloading fresh data from Binance...")

    if not cache_valid:
        logger.info("\n📥 Downloading data from Binance...")
        logger.info(f"   Symbol: {symbol}")
        logger.info(f"   Timeframe: {timeframe}")
        logger.info(f"   Period: {days} days")
        logger.info("   ⚠️  This may take 30-60 seconds depending on network...")

        try:
            # Importar cliente de Binance
            from binance.client import Client

            # Crear cliente sin credenciales (solo para datos públicos)
            client = Client("", "")

            # Calcular fechas
            end_date = datetime.now()
            start_date = end_date - timedelta(days=days)

            # Convertir timeframe al formato de Binance
            interval_map = {
                '1m': Client.KLINE_INTERVAL_1MINUTE,
                '3m': Client.KLINE_INTERVAL_3MINUTE,
                '5m': Client.KLINE_INTERVAL_5MINUTE,
                '15m': Client.KLINE_INTERVAL_15MINUTE,
                '30m': Client.KLINE_INTERVAL_30MINUTE,
                '1h': Client.KLINE_INTERVAL_1HOUR,
                '2h': Client.KLINE_INTERVAL_2HOUR,
                '4h': Client.KLINE_INTERVAL_4HOUR,
            }
            interval = interval_map.get(timeframe, Client.KLINE_INTERVAL_5MINUTE)

            # Descargar klines
            klines = client.get_historical_klines(
                symbol=symbol,
                interval=interval,
                start_str=start_date.strftime("%d %b %Y %H:%M:%S"),
                end_str=end_date.strftime("%d %b %Y %H:%M:%S")
            )

            logger.info(f"   ✅ Downloaded {len(klines)} candles")

            # Convertir a DataFrame
            df = pd.DataFrame(klines, columns=[
                'timestamp', 'open', 'high', 'low', 'close', 'volume',
                'close_time', 'quote_volume', 'trades', 'taker_buy_base',
                'taker_buy_quote', 'ignore'
            ])

            # Limpiar y convertir tipos
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            for col in ['open', 'high', 'low', 'close', 'volume']:
                df[col] = df[col].astype(float)

            # Guardar en caché
            logger.info(f"   💾 Saving to cache: {CACHE_FILE}")
            df.to_csv(CACHE_FILE, index=False)
            logger.info("   ✅ Cache saved successfully")

            metadata['source'] = 'binance_download'
            metadata['data_start'] = df['timestamp'].iloc[0].isoformat()
            metadata['data_end'] = df['timestamp'].iloc[-1].isoformat()

            return df, metadata

        except Exception as e:
            logger.error(f"\n❌ Error downloading from Binance: {e}")
            logger.warning("   Falling back to synthetic data...")

            # Fallback a datos sintéticos
            df = generate_synthetic_data(days, timeframe)
            metadata['source'] = 'synthetic_fallback'
            metadata['error'] = str(e)

            return df, metadata

    # Esto no debería alcanzarse, pero por seguridad
    logger.warning("Unexpected state in get_real_data, using synthetic")
    df = generate_synthetic_data(days, timeframe)
    metadata['source'] = 'synthetic_unexpected'
    return df, metadata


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


def run_single_backtest(params: Dict, shared_df: pd.DataFrame) -> Optional[Dict]:
    """
    Ejecuta un backtest con una configuración específica

    Esta función se ejecuta en un proceso separado (multiprocessing)

    Args:
        params: Diccionario con parámetros de configuración
        shared_df: DataFrame con datos históricos (compartido entre procesos)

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

        # Usar datos compartidos
        df = shared_df.copy()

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


def run_optimization(max_workers: Optional[int] = None, use_real_data: bool = True) -> Tuple[pd.DataFrame, Dict]:
    """
    Ejecuta optimización completa con Grid Search paralelo

    Args:
        max_workers: Número de workers (default: CPU count)
        use_real_data: Si True, usa datos reales de Binance (con caché)

    Returns:
        Tuple (DataFrame con todos los resultados, Dict con metadatos)
    """
    logger.info("=" * 70)
    logger.info("PARAMETER OPTIMIZATION - GRID SEARCH")
    logger.info("=" * 70)

    # ===== CARGAR DATOS =====
    if use_real_data:
        logger.info("\n⚠️  USANDO DATOS REALES DE BINANCE")
        logger.info("   Esto puede tomar más tiempo que con datos sintéticos.")
        logger.info("   Primera ejecución: ~30-60 segundos para descargar")
        logger.info("   Ejecuciones posteriores: <1 segundo (usa caché)\n")

        # Cargar datos reales con caché
        df_market, data_metadata = get_real_data(
            symbol=BACKTEST_CONFIG['symbol'],
            timeframe=BACKTEST_CONFIG['timeframe'],
            days=BACKTEST_CONFIG['days_back'],
            use_cache=True
        )
    else:
        logger.info("\n⚙️  USANDO DATOS SINTÉTICOS (Testing Mode)")
        logger.info("   Esto es más rápido pero menos realista.\n")

        df_market = generate_synthetic_data(
            days=BACKTEST_CONFIG['days_back'],
            timeframe=BACKTEST_CONFIG['timeframe']
        )
        data_metadata = {
            'source': 'synthetic',
            'symbol': BACKTEST_CONFIG['symbol'],
            'timeframe': BACKTEST_CONFIG['timeframe'],
            'days_requested': BACKTEST_CONFIG['days_back']
        }

    logger.info(f"\n📊 Dataset Summary:")
    logger.info(f"   Source: {data_metadata.get('source', 'unknown')}")
    logger.info(f"   Candles: {len(df_market)}")
    if 'data_start' in data_metadata and 'data_end' in data_metadata:
        logger.info(f"   Period: {data_metadata['data_start'][:10]} to {data_metadata['data_end'][:10]}")

    # Generar todas las combinaciones de parámetros
    param_names = list(PARAM_GRID.keys())
    param_values = list(PARAM_GRID.values())

    combinations = list(product(*param_values))
    total_combinations = len(combinations)

    logger.info(f"\n📋 Parameter Grid:")
    for name, values in PARAM_GRID.items():
        logger.info(f"  {name}: {values}")

    logger.info(f"\nTotal combinations to test: {total_combinations}")

    # Estimar tiempo según fuente de datos
    avg_time_per_test = 3 if use_real_data else 1
    estimated_time = (total_combinations * avg_time_per_test) / (max_workers or os.cpu_count())
    logger.info(f"Estimated time: ~{estimated_time:.0f} seconds ({estimated_time/60:.1f} minutes)\n")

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
        # Submit todas las tareas (pasando df_market a cada una)
        futures = {executor.submit(run_single_backtest, task, df_market): task for task in tasks}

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

    return df_results, data_metadata


def save_results(df_results: pd.DataFrame, data_metadata: Dict):
    """
    Guarda resultados en CSV y mejor configuración en JSON

    Args:
        df_results: DataFrame con resultados ordenados
        data_metadata: Metadatos del dataset usado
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
        'dataset': data_metadata,  # Agregar metadatos del dataset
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

    # Ejecutar optimización con datos reales
    df_results, data_metadata = run_optimization(
        max_workers=None,  # None = usar todos los cores
        use_real_data=True  # True = datos reales de Binance (con caché)
    )

    if df_results.empty:
        logger.error("❌ Optimization failed! No valid results.")
        return 1

    # Guardar resultados
    save_results(df_results, data_metadata)

    # Mostrar top resultados
    print_top_results(df_results, top_n=5)

    logger.info("\n✅ Optimization completed successfully!")
    logger.info(f"📁 Results saved to: {OUTPUT_DIR}/")
    logger.info(f"📊 Dataset: {data_metadata.get('source', 'unknown')}")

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
