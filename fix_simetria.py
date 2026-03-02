import os

# --- 1. MODIFICAR main_trading_system.py ---
file_path = 'main_trading_system.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # Pasar el regime a las estrategias
    content = content.replace(
        'signals = self._evaluate_strategies(market_data)',
        'signals = self._evaluate_strategies(market_data, regime)'
    )
    content = content.replace(
        'def _evaluate_strategies(self, market_data: Dict[str, Any]) -> List[StrategySignal]:',
        'def _evaluate_strategies(self, market_data: Dict[str, Any], regime=None) -> List[StrategySignal]:'
    )
    content = content.replace(
        "volumes=market_data.get('volumes')\n                )",
        "volumes=market_data.get('volumes'),\n                    regime=regime\n                )"
    )

    # Inyectar el filtro ALLOW_SHORTS antes de colocar la orden
    old_decision = "side = 'BUY' if decision.signal.name == 'BUY' else 'SELL'"
    new_decision = '''side = 'BUY' if decision.signal.name in ['BUY', 'LONG'] else 'SELL'
                        
                        allow_shorts = os.getenv('ALLOW_SHORTS', 'True').lower() == 'true'
                        if side == 'SELL' and not allow_shorts:
                            self.logger.warning("🚫 Shorts deshabilitados por configuración. Omitiendo trade.")
                            continue'''
                            
    if "allow_shorts = os.getenv" not in content and old_decision in content:
        content = content.replace(old_decision, new_decision)
        
    # En caso de que la variable decision esté formateada distinto:
    old_decision_2 = "side = 'BUY' if decision.signal.name in ['BUY', 'LONG'] else 'SELL'\n                        current_price"
    new_decision_2 = '''side = 'BUY' if decision.signal.name in ['BUY', 'LONG'] else 'SELL'
                        
                        allow_shorts = os.getenv('ALLOW_SHORTS', 'True').lower() == 'true'
                        if side == 'SELL' and not allow_shorts:
                            self.logger.warning("🚫 Shorts deshabilitados por configuración. Omitiendo trade.")
                            continue
                            
                        current_price'''
    if "allow_shorts = os.getenv" not in content and old_decision_2 in content:
         content = content.replace(old_decision_2, new_decision_2)

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
    print("✅ main_trading_system.py: Enlace de régimen y filtro ALLOW_SHORTS agregados.")

# --- 2. MODIFICAR smc_strategy.py ---
smc_path = 'strategies/smc_strategy.py'
if os.path.exists(smc_path):
    with open(smc_path, 'r', encoding='utf-8') as f:
        smc = f.read()

    # Añadir argumento regime a analyze()
    smc = smc.replace(
        "volumes=None\n    ) -> StrategySignal:",
        "volumes=None,\n        regime=None\n    ) -> StrategySignal:"
    )

    # Inyectar lógica de simetría antes del filtro lento de EMA
    old_ema = "if self.use_trend_filter:"
    new_ema = '''# Inyección de Régimen para Forzar Shorts/Longs
            if regime:
                regime_val = regime.trend_type.value if hasattr(regime.trend_type, 'value') else str(regime.trend_type).lower()
                current_price = closes[-1]
                
                # FORZAR CORTO si hay Bloque de Órdenes Bajista y la Macro cae
                if 'down' in regime_val and ob_signal == -1:
                    smc_signal = -1
                    all_reasons.insert(0, "STRONG SHORT: Regime DOWN + Bearish Order Block")
                    base_confidence = 85.0
                    
                # FORZAR LARGO si hay Bloque de Órdenes Alcista y la Macro sube
                elif 'up' in regime_val and ob_signal == 1:
                    smc_signal = 1
                    all_reasons.insert(0, "STRONG LONG: Regime UP + Bullish Order Block")
                    base_confidence = 85.0
                    
                # REVERSIÓN A LA MEDIA (Squeeze/Ranging)
                elif 'ranging' in regime_val:
                    mean_price = np.mean(closes[-20:])
                    if ob_signal == -1 and current_price > mean_price:
                        smc_signal = -1
                        all_reasons.insert(0, "RANGE SHORT: Reversion at Top of Range")
                        base_confidence = 75.0
                    elif ob_signal == 1 and current_price < mean_price:
                        smc_signal = 1
                        all_reasons.insert(0, "RANGE LONG: Reversion at Bottom of Range")
                        base_confidence = 75.0

            if self.use_trend_filter:'''

    if "Inyección de Régimen para Forzar" not in smc:
        smc = smc.replace(old_ema, new_ema)

    with open(smc_path, 'w', encoding='utf-8') as f:
        f.write(smc)
    print("✅ smc_strategy.py: Simetría de Shorts y reversión en rango activada.")

print("🚀 ¡Parche de Inteligencia Direccional aplicado con éxito!")
