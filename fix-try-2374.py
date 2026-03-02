import re

print('[REPARACIÓN TRY/EXCEPT] Iniciando fix en línea ~2374...')

try:
    with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
        code = f.read()

    # Patrón para encontrar try incompleto cerca de cancel_all_algo_open_orders
    # Captura desde try hasta el if hasattr sin except/finally
    pattern = r'(try:\s*(?:[^\n]*\n\s*)*?self\.client\.futures_cancel_all_open_orders.*?\n\s*if\s+hasattr\(self\.client,\s*[\'"]futures_cancel_all_algo_open_orders[\'"]\):.*?)(\n\s*(?!except|finally|def|class|$))'

    def add_except(match):
        block = match.group(1)
        after = match.group(2) or ''
        if 'except' not in block.lower() and 'finally' not in block.lower():
            fixed_block = block.rstrip() + '\n    except Exception as e:\n        print(f"Error en cancelación de algo orders: {e}")\n        pass'
            print('[OK] Bloque try incompleto reparado con except')
            return fixed_block + after
        else:
            print('[SKIP] El bloque ya tenía except/finally')
            return block + after

    new_code = re.sub(pattern, add_except, code, flags=re.DOTALL | re.MULTILINE)

    if new_code == code:
        print('[ADVERTENCIA] No se encontró el patrón exacto. Intentando patrón alternativo más amplio...')
        alt_pattern = r'(try:\s*(?:[^\n]*\n\s*)*?futures_cancel_all_algo_open_orders.*?)(\n\s*(?!except|finally))'
        new_code = re.sub(alt_pattern, r'\1\n    except Exception as e:\n        print(f"Error cancel algo: {e}")\n        pass\2', code, flags=re.DOTALL)

    if new_code != code:
        with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
            f.write(new_code)
        print('[ÉXITO] Archivo binance_bot_2.py reparado. Prueba ahora el bot.')
    else:
        print('[NO MODIFICADO] No se detectó bloque try incompleto. Revisa manualmente línea 2374.')

    print('Recomendación: ejecuta python run_integrated_bot.py --gui')
except Exception as e:
    print(f'Error al aplicar el parche: {e}')
    print('Solución manual recomendada:')
    print('1. Abre binance_bot_2.py en VS Code')
    print('2. Ve a línea 2374')
    print('3. Busca el "try:" más cercano arriba')
    print('4. Agrega justo debajo del bloque (misma indentación):')
    print('    except Exception as e:')
    print('        print(f"Error: {e}")')
    print('        pass')
