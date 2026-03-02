import binance.client

_orig_create = binance.client.Client.futures_create_order
def _patched_create(self, kwargs):
    res = _orig_create(self, kwargs)
    if isinstance(res, dict):
        if 'orderId' not in res:
            if 'algoId' in res:
                res['orderId'] = res['algoId']
            elif 'clientOrderId' in res:
                res['orderId'] = res['clientOrderId']
            else:
                import time
                res['orderId'] = int(time.time() * 1000)
    return res
binance.client.Client.futures_create_order = _patched_create

_orig_cancel = binance.client.Client.futures_cancel_order
def _patched_cancel(self, kwargs):
    try:
        return _orig_cancel(self, kwargs)
    except Exception as e:
        if 'orderId' in kwargs:
            try:
                return self.futures_cancel_algo_order(symbol=kwargs.get('symbol'), algoId=kwargs.get('orderId'))
            except:
                pass
        raise e
binance.client.Client.futures_cancel_order = _patched_cancel

_orig_cancel_all = binance.client.Client.futures_cancel_all_open_orders
def _patched_cancel_all(self, kwargs):
    try:
        res = _orig_cancel_all(self, kwargs)
    except:
        res = None
    try:
        self.futures_cancel_all_algo_open_orders(symbol=kwargs.get('symbol'))
    except:
        pass
    return res
binance.client.Client.futures_cancel_all_open_orders = _patched_cancel_all
print(' [PARCHE GLOBAL] Binance Algo Orders parcheadas con exito.')
