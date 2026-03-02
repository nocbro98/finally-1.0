import re

try:
    with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
        code = f.read()

    # 1. Fix para obtener orderId desde algoId si es una orden algorítmica
    code = code.replace(
        "order = self.client.futures_create_order(params)",
        "order = self.client.futures_create_order(params)\n"
        "    if 'orderId' not in order and 'algoId' in order:\n"
        "        order['orderId'] = order['algoId']"
    )

    # 2. Cancelar también órdenes algorítmicas al cancelar todo
    code = code.replace(
        "self.client.futures_cancel_all_open_orders(symbol=Config.SYMBOL)",
        "self.client.futures_cancel_all_open_orders(symbol=Config.SYMBOL)\n"
        "    if hasattr(self.client, 'futures_cancel_all_algo_open_orders'):\n"
        "        try:\n"
        "            self.client.futures_cancel_all_algo_open_orders(symbol=Config.SYMBOL)\n"
        "        except:\n"
        "            pass"
    )

    # 3. Fix para cancelar SL individual (con re.sub por ser multilínea y con indentación variable)
    old_cancel_pattern = r"([ \t]*)self\.order_manager\.client\.futures_cancel_order\(\s*symbol=Config\.SYMBOL,\s*orderId=pos_data\['sl_order_id'\]\s*\)"
    
    new_cancel_replacement = (
        r"\1try:\n"
        r"\1    self.order_manager.client.futures_cancel_order(symbol=Config.SYMBOL, orderId=pos_data['sl_order_id'])\n"
        r"\1except:\n"
        r"\1    if hasattr(self.order_manager.client, 'futures_cancel_algo_order'):\n"
        r"\1        try:\n"
        r"\1            self.order_manager.client.futures_cancel_algo_order(symbol=Config.SYMBOL, algoId=pos_data['sl_order_id'])\n"
        r"\1        except:\n"
        r"\1            pass"
    )
    
    code = re.sub(old_cancel_pattern, new_cancel_replacement, code, flags=re.MULTILINE)

    with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
        f.write(code)

    print('¡PARCHE DE ALGO ORDERS APLICADO CON ÉXITO!')
    print('Se aplicaron fixes para:')
    print('  - Mapear algoId → orderId')
    print('  - Cancelar también todas las algo orders')
    print('  - Manejar cancelación de SL con try/except para algo orders')

except Exception as e:
    print('ERROR al aplicar el parche:')
    print(e)