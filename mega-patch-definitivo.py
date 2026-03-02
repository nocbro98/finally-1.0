import os

print('[INICIO] Aplicando parche definitivo...')

# 1. FIX DE LA FLECHA Y CIERRE AGRESIVO DE TENDENCIA
try:
    with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
        bot_code = f.read()
    
    bot_code = bot_code.replace(' → ', ' ->')
    bot_code = bot_code.replace('confidence > 80:', 'confidence >= 60: ')
    
    with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
        f.write(bot_code)
    
    print('[OK] Flecha unicode reemplazada y umbral de confianza bajado a >=60')
except Exception as e:
    print(f'Error en binance_bot_2.py: {e}')

# 2. FIX DEFINITIVO DEL RELOJ (UPTIME) EN LA GUI
try:
    with open('gui/modern_trading_gui.py', 'r', encoding='utf-8') as f:
        gui_code = f.read()

    # Patrón de inicio del bot (ajustado para coincidir mejor)
    old_start = '''def _start_bot(self):
    """Inicia el bot en background thread"""'''

    new_start = '''def _start_bot(self):
    """Inicia el bot en background thread"""
    self.uptime_seconds = 0
    if self.state == GUIState.RUNNING:'''

    if 'self.uptime_seconds = 0' not in gui_code:
        gui_code = gui_code.replace(old_start, new_start)
        print('[OK] Inicialización de uptime agregada en _start_bot')
    else:
        print('[SKIP] Uptimes ya estaba inicializado en _start_bot')

    # Patrón del loop periódico (actualización cada 100ms)
    old_periodic = '''# Procesar queue de actualizaciones
    self._process_update_queue()
    
    # Actualizar cada 100ms para mayor responsividad
    self.root.after(100, self._start_periodic_update)'''

    new_periodic = '''# Procesar queue de actualizaciones
    self._process_update_queue()
    
    # Actualizar uptime cada segundo si el bot está corriendo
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
    
    # Actualizar cada 100ms para mayor responsividad
    self.root.after(100, self._start_periodic_update)'''

    if 'last_uptime_tick' not in gui_code:
        gui_code = gui_code.replace(old_periodic, new_periodic)
        print('[OK] Lógica de actualización de uptime agregada en loop periódico')
    else:
        print('[SKIP] Lógica de uptime ya existía en el loop periódico')

    with open('gui/modern_trading_gui.py', 'w', encoding='utf-8') as f:
        f.write(gui_code)
    
    print('[OK] Archivo GUI modificado con éxito')
except Exception as e:
    print(f'Error en gui/modern_trading_gui.py: {e}')

print('✔️ [PARCHE DEFINITIVO] Completado. Puedes correr el bot ahora.')
