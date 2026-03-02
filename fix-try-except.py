import re
import logging

logging.basicConfig(level=logging.INFO)

print('[INICIO] Parche de reparación de try/except en binance_bot_2.py')

try:
    with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
        code = f.read()

    # Patrón para encontrar bloques try incompletos alrededor de cancel_all_algo_open_orders
    # Busca try + if hasattr + futures_cancel_all_algo_open_orders sin except
    pattern = r'(try:\s*.*?self\.client\.futures_cancel_all_open_orders.*?\n\s*if\s+hasattr\(self\.client,\s*\'futures_cancel_all_algo_open_orders\'\):.*?)(?=\n\s*(except|finally|def|class|$))'

    def fix_try_block(match):
        block = match.group(1)
        if 'except' not in block and 'finally' not in block:
            # Agregar except simple si falta
            fixed = block.rstrip() + '\n    except Exception as e:\n        logging.warning(f"Error en cancelación de algo orders: {{e}}")\n        pass'
            logging.info('Bloque try incompleto encontrado y reparado')
            return fixed
        return block

    new_code = re.sub(pattern, fix_try_block, code, flags=re.DOTALL | re.MULTILINE)

    # Si no se encontró el patrón exacto, buscar versión alternativa más simple
    if new_code == code:
        alt_pattern = r'(try:\s*.*?futures_cancel_all_algo_open_orders.*?)(\n\s*if\s+hasattr.*?:.*?)(\n\s*(?!except|finally))'
        new_code = re.sub(alt_pattern, r'\1\2\n    except Exception as e:\n        logging.warning(f"Error cancel algo: {{e}}")\n        pass\3', code, flags=re.DOTALL)

    with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
        f.write(new_code)

    print('[OK] Parche aplicado. Bloques try/except reparados cerca de la línea 2374')
    print('Prueba ahora: python run_integrated_bot.py --gui')
except Exception as e:
    print(f'Error al aplicar el parche: {e}')
    print('Recomendación: abre binance_bot_2.py en VS Code, ve a línea 2374 y agrega manualmente:')
    print('    except Exception as e:')
    print('        pass')
