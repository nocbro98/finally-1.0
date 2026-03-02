import os

file_path = 'main_trading_system.py'
if os.path.exists(file_path):
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()

    # 1. Reemplazar el TODO por la logica de entrada y colocacion de Limit TP
    old_todo = '''                # 6. Tomar decisión de trading
                if decision.should_trade():
                    self.logger.info(f"Signal detected: {decision.signal.name}")
                    # TODO: Implementar lógica de ejecución de órdenes
                    # Por ahora solo log
                else:
                    self.logger.info("No trade signal. Waiting for next iteration.")'''

    new_exec = '''                # 6. Tomar decisión de trading
                if decision.should_trade():
                    self.logger.info(f"Signal detected: {decision.signal.name}")
                    try:
                        side = 'BUY' if decision.signal.name == 'BUY' else 'SELL'
                        current_price = market_data['closes'][-1]
                        
                        # Cálculo rápido de tamaño de posición (1.5% de riesgo base)
                        balance = self.connection_manager.get_account_balance()
                        risk_amount = balance * 0.015 * self.leverage
                        qty = round(risk_amount / current_price, 3)
                        
                        if qty > 0:
                            # 1. Entrada Market
                            entry_order = self.connection_manager.client.futures_create_order(
                                symbol=self.symbol,
                                side=side,
                                type='MARKET',
                                quantity=qty,
                                newClientOrderId=self.order_registry.generate_client_order_id(self.symbol, 'ENTRY')
                            )
                            self.logger.info(f"✅ Orden de entrada realizada: {entry_order.get('orderId')}")
                            
                            # 2. Calcular Take Profit (Limit) y Stop Loss (Market)
                            rr_planificado = 2.0
                            riesgo_pct = 0.015 # 1.5% ATR aproximado
                            stop_distance = current_price * riesgo_pct
                            
                            if side == 'BUY':
                                tp_price = round(current_price + (stop_distance * rr_planificado), 1)
                                sl_price = round(current_price - stop_distance, 1)
                                tp_side = 'SELL'
                            else:
                                tp_price = round(current_price - (stop_distance * rr_planificado), 1)
                                sl_price = round(current_price + stop_distance, 1)
                                tp_side = 'BUY'
                                
                            # 3. Colocar TP Limit Único (100% qty, reduce_only)
                            tp_order = self.connection_manager.client.futures_create_order(
                                symbol=self.symbol,
                                side=tp_side,
                                type='LIMIT',
                                price=tp_price,
                                timeInForce='GTC',
                                quantity=qty,
                                reduceOnly=True,
                                newClientOrderId=self.order_registry.generate_client_order_id(self.symbol, 'TP')
                            )
                            self.logger.info(f"🎯 TP único Limit colocado a {tp_price}: {tp_order.get('orderId')}")
                            
                            # 4. Colocar SL de protección
                            sl_order = self.connection_manager.client.futures_create_order(
                                symbol=self.symbol,
                                side=tp_side,
                                type='STOP_MARKET',
                                stopPrice=sl_price,
                                closePosition=True,
                                newClientOrderId=self.order_registry.generate_client_order_id(self.symbol, 'SL')
                            )
                            self.logger.info(f"🛡️ SL colocado a {sl_price}: {sl_order.get('orderId')}")
                            
                            # Guardar estado local para el monitor del loop
                            if self.state_store:
                                self.state_store.set('active_tp_trade', {'side': side, 'tp_price': tp_price})
                                
                    except Exception as e:
                        self.logger.error(f"❌ Entrada fallida: {e}")
                else:
                    self.logger.info("No trade signal. Waiting for next iteration.")'''

    # 2. Inyectar el monitor en el loop justo después de recibir los datos del mercado
    old_market_data = '''                # 2. Obtener datos de mercado
                market_data = self._get_market_data()
                if not market_data:
                    self.logger.warning("Failed to get market data. Skipping iteration.")
                    time.sleep(self.loop_interval)
                    continue'''

    new_market_data = '''                # 2. Obtener datos de mercado
                market_data = self._get_market_data()
                if not market_data:
                    self.logger.warning("Failed to get market data. Skipping iteration.")
                    time.sleep(self.loop_interval)
                    continue

                # --- MONITOREO DE TP FORZADO (Anti-Slippage) ---
                try:
                    positions = self.connection_manager.client.futures_position_information(symbol=self.symbol)
                    current_price = float(self.connection_manager.client.futures_symbol_ticker(symbol=self.symbol)['price'])
                    active_trade = self.state_store.get('active_tp_trade') if self.state_store else None
                    
                    for pos in positions:
                        pos_amt = float(pos['positionAmt'])
                        if pos_amt != 0 and active_trade:
                            tp_price = active_trade['tp_price']
                            trade_side = active_trade['side']
                            
                            # Validar cruce de TP
                            if (trade_side == 'BUY' and current_price >= tp_price) or \
                               (trade_side == 'SELL' and current_price <= tp_price):
                                
                                self.logger.warning(f"⚠️ Precio cruzó TP ({tp_price}) pero posición sigue abierta. Forzando cierre a mercado.")
                                close_side = 'SELL' if pos_amt > 0 else 'BUY'
                                
                                close_order = self.connection_manager.client.futures_create_order(
                                    symbol=self.symbol,
                                    side=close_side,
                                    type='MARKET',
                                    quantity=abs(pos_amt),
                                    reduceOnly=True
                                )
                                self.logger.info(f"✅ Cierre forzado exitoso: {close_order.get('orderId')}")
                                
                                # Limpieza y cancelación de órdenes sobrantes
                                self.connection_manager.client.futures_cancel_all_open_orders(symbol=self.symbol)
                                if self.state_store:
                                    self.state_store.delete('active_tp_trade')
                except Exception as e:
                    self.logger.error(f"Error en monitor de posiciones: {e}")
                # -----------------------------------------------'''

    if "self.logger.info(\"No trade signal. Waiting for next iteration.\")" in content:
        content = content.replace(old_todo, new_exec)
        
    if "# --- MONITOREO DE TP FORZADO" not in content:
        content = content.replace(old_market_data, new_market_data)

    with open(file_path, 'w', encoding='utf-8') as f:
        f.write(content)
        
    print('✅ [MAIN SYSTEM] Ejecución de órdenes y Monitoreo Anti-Slippage inyectado con éxito.')
else:
    print('❌ Archivo main_trading_system.py no encontrado.')
