import re

with open('gui/modern_trading_gui.py', 'r', encoding='utf-8') as f:
    code = f.read()

# 1. Agregar el temporizador al momento de dar click en Iniciar
old_start = 'def _start_bot(self):\n    """Inicia el bot en background thread"""'

new_start = '''def _start_bot(self):
    """Inicia el bot en background thread"""
    self.uptime_seconds = 0
    if self.state == GUIState.RUNNING:'''

code = code.replace(old_start, new_start)

# 2. Actualizar el Uptime constantemente dentro del loop que corre cada 100ms
old_periodic = '''def _start_periodic_update(self):
    """Inicia actualizador periódico"""
    # Procesar queue de actualizaciones
    self._process_update_queue()
    # Actualizar cada 100ms para mayor responsividad
    self.root.after(100, self._start_periodic_update)'''

new_periodic = '''def _start_periodic_update(self):
    """Inicia actualizador periódico"""
    # Procesar queue de actualizaciones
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

code = code.replace(old_periodic, new_periodic)

with open('gui/modern_trading_gui.py', 'w', encoding='utf-8') as f:
    f.write(code)

print('✔️ [GUI ACTUALIZADA] Reloj de Uptime animado en tiempo real.')
