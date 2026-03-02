import os

file_path = 'main_trading_system.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    old_regime = '''                # 3. Detectar régimen
                regime = self._detect_regime(market_data)
                if regime:
                    self.logger.info(
                        f"Regime: {regime.trend_type.value}, "
                        f"ADX: {regime.trend_strength:.1f}, "
                        f"Volatility: {regime.volatility_percentile:.0f}%ile"
                    )'''

    new_regime = '''                # 3. Detectar régimen
                regime = self._detect_regime(market_data)
                if regime:
                    self.logger.info(
                        f"Regime: {regime.trend_type.value}, "
                        f"ADX: {regime.trend_strength:.1f}, "
                        f"Volatility: {regime.volatility_percentile:.0f}%ile"
                    )
                    
                    # --- CIERRE DE EMERGENCIA POR INVERSION DE TENDENCIA ---
                    try:
                        positions = self.connection_manager.client.futures_position_information(symbol=self.symbol)
                        for pos in positions:
                            pos_amt = float(pos['positionAmt'])
                            if pos_amt != 0:
                                pos_side = 'LONG' if pos_amt > 0 else 'SHORT'
                                regime_val = regime.trend_type.value if hasattr(regime.trend_type, 'value') else str(regime.trend_type)
                                
                                is_reversal = False
                                # Si estamos LONG y la tendencia cambia a DOWN
                                if pos_side == 'LONG' and 'down' in regime_val.lower():
                                    is_reversal = True
                                # Si estamos SHORT y la tendencia cambia a UP
                                elif pos_side == 'SHORT' and 'up' in regime_val.lower():
                                    is_reversal = True
                                    
                                if is_reversal:
                                    self.logger.warning(f"🔄 Inversión de tendencia detectada ({regime_val}). Cerrando posición {pos_side} de emergencia.")
                                    close_side = 'SELL' if pos_side == 'LONG' else 'BUY'
                                    
                                    # Ejecutar cierre a mercado completo
                                    close_order = self.connection_manager.client.futures_create_order(
                                        symbol=self.symbol,
                                        side=close_side,
                                        type='MARKET',
                                        quantity=abs(pos_amt),
                                        reduceOnly=True
                                    )
                                    self.logger.info(f"✅ Cerrado exitosamente por cambio de régimen: {close_order.get('orderId')}")
                                    
                                    # Limpiar las órdenes huérfanas (SL y TP viejos)
                                    self.connection_manager.client.futures_cancel_all_open_orders(symbol=self.symbol)
                                    if self.state_store:
                                        self.state_store.delete('active_tp_trade')
                    except Exception as e:
                        self.logger.error(f"❌ Error comprobando inversión de régimen: {e}")
                    # -------------------------------------------------------'''

    if "# --- CIERRE DE EMERGENCIA POR INVERSION DE TENDENCIA ---" not in content:
        content = content.replace(old_regime, new_regime)
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(content)
        print('✅ [MOTOR ACTUALIZADO] Cierre por inversión de tendencia inyectado en el loop.')
    else:
        print('⚠️ El cierre por inversión de tendencia ya estaba inyectado.')
else:
    print('❌ Archivo main_trading_system.py no encontrado.')
