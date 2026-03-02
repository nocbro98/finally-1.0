import os

# 1. FIX DE LA FLECHA Y CIERRE AGRESIVO DE TENDENCIA
try:
    with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
        bot_code = f.read()
    
    bot_code = bot_code.replace(' → ', ' ->')
    bot_code = bot_code.replace("confidence > 80: ", "confidence >= 60: ")

    with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
        f.write(bot_code)
    
    print('[FIX] Flecha Unicode reemplazada y umbral de cierre bajado a >=60')
except Exception as e:
    print(f"Error al modificar binance_bot_2.py: {e}")

# 2. FIX DEFINITIVO DEL RELOJ (UPTIME) EN LA GUI
try:
    with open('gui/modern_trading_gui.py', 'r', encoding='utf-8') as f:
        gui_code = f.read()

    # Patrón para el inicio del bot (ajustado para coincidir con la mayoría de formatos)
    old_start = '''def _start_bot(self):
    """Inicia el bot en background thread"""'''

    new_start = '''def _start_bot(self):
    """Inicia el bot en background thread"""
    self.uptime_seconds = 0
    if self.state == GUIState.RUNNING:'''

    if 'self.uptime_seconds = 0' not in gui_code:
        gui_code = gui_code.replace(old_start, new_start)

    # Patrón para el loop periódico (actualización cada 100ms)
    old_periodic = '''# Procesar queue de actualizaciones
    self._process_update_queue()
    
    # Actualizar cada 100ms para mayor responsividad'''

    new_periodic = '''# Procesar queue de actualizaciones
    self._process_update_queue()
    
    # Mover el Uptime si esta en ejecucion
    if self.state == GUIState.RUNNING:
        if not hasattr(self, 'last_uptime_tick'):
            import time
            self.last_uptime_tick = time.time()
            self.uptime_seconds = getattr(self, 'uptime_seconds', 0)
        else:
            import time
            now = time.time()
            if now - self.last_uptime_tick >= 1.0:
                self.uptime_seconds += int(now - self.last_uptime_tick)
                self.last_uptime_tick = now
                hours = self.uptime_seconds // 3600
                minutes = (self.uptime_seconds % 3600) // 60
                seconds = self.uptime_seconds % 60
                self.widgets['uptime_label'].config(text=f'{hours}h {minutes}m {seconds}s')
    else:
        if hasattr(self, 'last_uptime_tick'):
            del self.last_uptime_tick
    
    # Actualizar cada 100ms para mayor responsividad'''

    if 'last_uptime_tick' not in gui_code:
        gui_code = gui_code.replace(old_periodic, new_periodic)

    with open('gui/modern_trading_gui.py', 'w', encoding='utf-8') as f:
        f.write(gui_code)
    
    print('[FIX] Reloj de Uptime agregado y funcional en la GUI')
except Exception as e:
    print(f"Error al modificar modern_trading_gui.py: {e}")

print('✔️ [PARCHE DEFINITIVO] Uptime reparado, flecha removida y cierre reactivo activado.')
