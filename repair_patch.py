import re

# 1. Quitar la flecha unicode y hacer el cierre por tendencia más reactivo
with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
    code = f.read()

code = code.replace('→', '->')
code = code.replace('confidence[ > 80:', 'confidence[ >= 60:')  # más reactivo

with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
    f.write(code)

print('[BUGFIX] Flechas Unicode reemplazadas y umbral de confianza bajado a >=60')

# 2. Arreglar Uptime en modern_trading_gui.py
with open('gui/modern_trading_gui.py', 'r', encoding='utf-8') as f:
    gui_code = f.read()

# Fix para iniciar uptime al empezar el bot
old_start = '''def _start_bot(self):
    """Inicia el bot en background thread"""'''

new_start = '''def _start_bot(self):
    """Inicia el bot en background thread"""
    self.uptime_seconds = 0
    if self.state == GUIState.RUNNING:'''

if "self.uptime_seconds = 0" not in gui_code:
    gui_code = gui_code.replace(old_start, new_start)

# Fix para actualizar uptime cada segundo dentro del loop periódico
old_periodic = '''# Procesar queue de actualizaciones
self._process_update_queue()
# Actualizar cada 100ms para mayor responsividad
self.root.after(100, self._start_periodic_update)'''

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
    # Actualizar cada 100ms para mayor responsividad
    self.root.after(100, self._start_periodic_update)
else:
    if hasattr(self, 'last_uptime_tick'):
        del self.last_uptime_tick'''

if "last_uptime_tick" not in gui_code:
    gui_code = gui_code.replace(old_periodic, new_periodic)

with open('gui/modern_trading_gui.py', 'w', encoding='utf-8') as f:
    f.write(gui_code)

print('[REPARACIÓN COMPLETA] Flechas Unicode eliminadas, Uptime arreglado y cierre más reactivo.')
