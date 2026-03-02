import re

with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
    code = f.read()
code = code.replace('ATR_MULTIPLIER = 2.0', 'ATR_MULTIPLIER = 2.5')
code = code.replace('stop_distance * 1.5', 'stop_distance * 1.2')
code = code.replace('stop_distance * 2.5', 'stop_distance * 2.0')
code = code.replace('stop_distance * 4.0', 'stop_distance * 3.0')
code = code.replace('values[-50:]', 'values[-150:]')
code = code.replace('range(len(closes) - 3, len(closes) - 2)', 'range(len(closes) - 15, len(closes) - 2)')
code = code.replace('range(len(highs) - 2)', 'range(len(highs) - 5)') # Mejorar FVG

with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
    f.write(code)

print('✅ [OPTIMIZACION] Matematicas de estrategias ajustadas al perfil agresivo.')
