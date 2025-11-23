# 🎯 Parameter Optimization System

Sistema avanzado de optimización de parámetros para maximizar el rendimiento del bot de trading.

## 📋 Descripción

Este sistema utiliza **Grid Search paralelo** con **multiprocessing** para encontrar la configuración óptima de parámetros que maximice el Profit Factor y minimice el Drawdown.

## 🚀 Uso Rápido

```bash
# 1. Instalar dependencias (si no está hecho)
pip install -r requirements.txt

# 2. Ejecutar optimización
python run_optimization.py

# 3. Los resultados se guardarán en:
#    - optimization_results/optimization_results.csv (todos los resultados)
#    - optimization_results/best_params.json (mejor configuración)
```

## 📊 Parámetros Optimizados

El sistema optimiza los siguientes parámetros:

| Parámetro | Descripción | Rango Probado |
|-----------|-------------|---------------|
| `risk_reward` | Ratio riesgo/recompensa | [1.5, 2.0, 2.5, 3.0] |
| `vsa_vol_threshold` | Umbral de volumen VSA | [1.5, 2.0, 2.5] |
| `vsa_spread_threshold` | Umbral de spread VSA | [0.7, 0.8, 0.9] |
| `sl_atr_multiplier` | Multiplicador de ATR para SL | [1.0, 1.5, 2.0] |
| `swing_length` | Longitud de swings | [8, 10, 12] |
| `fvg_threshold` | Umbral de Fair Value Gap | [0.0005, 0.001, 0.0015] |

**Total de combinaciones**: 4 × 3 × 3 × 3 × 3 × 3 = **972 backtests**

## 🧮 Métrica de Calidad

El sistema utiliza una métrica personalizada para evaluar cada configuración:

```
Quality Score = (Total Return % × Win Rate %) / Max Drawdown %
```

### Filtros Automáticos

Las configuraciones son **descartadas** si:
- ❌ Max Drawdown > 20% (riesgo inaceptable)
- ❌ Trades < 10 (muestra insuficiente)
- ❌ Total Return ≤ 0% (perdedor neto)

### Penalizaciones

- 🔻 Trades < 20: Score × 0.8
- 🔻 Profit Factor < 1.0: Score × 0.5
- 🔻 Sharpe Ratio < 0: Score × 0.7

## 📁 Archivos Generados

### optimization_results.csv

CSV completo con todos los resultados ordenados por quality_score:

```csv
config_id,total_return_pct,win_rate,profit_factor,max_drawdown_pct,total_trades,sharpe_ratio,quality_score,params
1,45.2,62.5,2.3,8.5,85,1.8,332.5,"{...}"
2,38.7,58.3,1.9,7.2,92,1.5,313.2,"{...}"
...
```

### best_params.json

Configuración óptima encontrada:

```json
{
  "optimization_date": "2025-11-23T10:30:45",
  "quality_score": 332.5,
  "performance": {
    "total_return_pct": 45.2,
    "win_rate": 62.5,
    "profit_factor": 2.3,
    "max_drawdown_pct": 8.5,
    "total_trades": 85,
    "sharpe_ratio": 1.8
  },
  "parameters": {
    "risk_reward": 2.5,
    "vsa_vol_threshold": 2.0,
    "vsa_spread_threshold": 0.8,
    "sl_atr_multiplier": 1.5,
    "swing_length": 10,
    "fvg_threshold": 0.001
  }
}
```

## 🔧 Integración con el Bot

Los parámetros optimizados se cargan automáticamente:

```python
from config_loader import get_strategy_params
from strategies.smc_strategy import SMCStrategy

# Carga parámetros optimizados (si existen) o usa defaults
params = get_strategy_params(use_optimized=True)

# Crea estrategia con parámetros óptimos
strategy = SMCStrategy(**params)
```

## ⚙️ Configuración Avanzada

### Modificar Grid de Parámetros

Edita `run_optimization.py`:

```python
PARAM_GRID = {
    'risk_reward': [1.5, 2.0, 2.5, 3.0, 3.5],  # Agregar más valores
    'vsa_vol_threshold': [1.5, 2.0, 2.5],
    # ... otros parámetros
}
```

### Cambiar Período de Backtesting

```python
BACKTEST_CONFIG = {
    'symbol': 'BTCUSDT',
    'timeframe': '5m',
    'days_back': 60,  # Cambiar a 60 días
    'initial_capital': 10000.0
}
```

### Ajustar Filtros de Calidad

```python
MAX_DRAWDOWN_THRESHOLD = 15.0  # Más estricto (default: 20%)
MIN_TRADES = 20  # Más trades requeridos (default: 10)
```

## 🚀 Performance

### Multiprocessing

El sistema usa todos los cores de CPU disponibles por defecto:

```python
# Usar todos los cores (recomendado)
run_optimization(max_workers=None)

# Limitar a 4 workers
run_optimization(max_workers=4)
```

### Tiempo Estimado

Para 972 combinaciones en un CPU de 8 cores:
- **Tiempo estimado**: ~4-5 minutos
- **Backtests por segundo**: ~3-4

## 📈 Interpretar Resultados

### TOP 5 Example Output

```
================================== TOP 5 CONFIGURATIONS ==================================
Rank | Return % | Win Rate | PF   | MaxDD % | Trades | Sharpe | Score
--------------------------------------------------------------------------------------
1    | 45.20%   | 62.5%    | 2.30 | 8.50%   | 85     | 1.80   | 332.5
2    | 38.70%   | 58.3%    | 1.90 | 7.20%   | 92     | 1.50   | 313.2
3    | 42.10%   | 55.8%    | 2.10 | 9.10%   | 78     | 1.65   | 258.4
4    | 35.50%   | 60.2%    | 1.75 | 8.80%   | 88     | 1.42   | 243.1
5    | 39.20%   | 54.5%    | 1.85 | 10.20%  | 94     | 1.38   | 209.5
```

### Qué Buscar

✅ **Buen Balance**:
- Return > 30%
- Win Rate > 55%
- Max Drawdown < 10%
- Profit Factor > 1.8
- Sharpe Ratio > 1.5

⚠️ **Red Flags**:
- Win Rate muy alta (>75%) pero pocos trades → sobreajuste
- Return muy alto (>100%) con DD bajo → probablemente datos sintéticos
- Trades < 50 → muestra pequeña, poca confianza

## 🔄 Workflow Completo

```mermaid
graph TD
    A[Ejecutar run_optimization.py] --> B[Grid Search Paralelo]
    B --> C[972 Backtests]
    C --> D[Calcular Quality Scores]
    D --> E[Filtrar por DD < 20%]
    E --> F[Ordenar por Score]
    F --> G[Guardar CSV + JSON]
    G --> H[Bot carga best_params.json]
    H --> I[Trading con parámetros óptimos]
```

## 🐛 Troubleshooting

### Error: "No valid results"

**Causa**: Todos los backtests fueron descartados por los filtros.

**Solución**:
```python
# Aflojar los filtros en run_optimization.py
MAX_DRAWDOWN_THRESHOLD = 25.0  # Era 20.0
MIN_TRADES = 5  # Era 10
```

### Proceso muy lento

**Causa**: Usando datos reales de Binance en lugar de sintéticos.

**Solución**:
```python
# En run_optimization.py, verificar que uses datos sintéticos para testing
df = generate_synthetic_data(...)  # Rápido
# vs
df = load_real_data_from_binance(...)  # Lento
```

### JSON no se carga

**Causa**: Ruta incorrecta o permisos.

**Verificar**:
```bash
ls -la optimization_results/
cat optimization_results/best_params.json
```

## 📚 Referencias

- **Grid Search**: Búsqueda exhaustiva de parámetros
- **Multiprocessing**: Paralelización en Python
- **Sharpe Ratio**: Medida de retorno ajustado por riesgo
- **Max Drawdown**: Pérdida máxima desde un pico

## 🎓 Próximos Pasos

1. **Walk-Forward Optimization**: Validar parámetros en períodos futuros
2. **Genetic Algorithms**: Optimización más inteligente que grid search
3. **Online Learning**: Ajustar parámetros en tiempo real
4. **Multi-Objective**: Optimizar múltiples métricas simultáneamente

---

**Desarrollado por**: Claude AI
**Fecha**: 2025-11-23
**Versión**: 1.0.0
