import pandas as pd  # por si acaso, aunque probablemente ya esté importado

with open('binance_bot_2.py', 'r', encoding='utf-8') as f:
    code = f.read()

code = code.replace("df['pnl']", "df['pnl_usdt']")
code = code.replace("'pnl' in df.columns", "'pnl_usdt' in df.columns")
code = code.replace("'pnl': row.get('pnl', 0) if 'pnl' in row else 0", "'pnl': row.get('pnl_usdt', 0) if 'pnl_usdt' in row else 0")

code = code.replace(
    'def start_bot(self):\n    """Iniciar el bot de trading"""\n    self.bot.start()',
    'def start_bot(self):\n    """Iniciar el bot de trading"""\n    self.session_start_time = import(\"datetime\").datetime.now()\n    self.bot.start()'
)

code = code.replace("('Sharpe Ratio:', '0.00')", "('Ganadas (Sesión):', '0')")
code = code.replace("('Consecutive Losses:', '0')", "('Pérdidas (Sesión):', '0')")

old_labels = ''' self.stats_labels['Sharpe Ratio:'].config(text="N/A") # Requiere más cálculo
            self.stats_labels['Avg Win:'].config(text=f"")
            self.stats_labels['Avg Loss:'].config(text=f"")
            self.stats_labels['Consecutive Losses:'].config(text=str(consecutive_losses))'''

new_labels = ''' session_wins = 0
            session_losses = 0
            if hasattr(self, 'session_start_time') and 'timestamp' in df.columns and 'pnl_usdt' in df.columns:
                try:
                    start_iso = self.session_start_time.isoformat()
                    session_df = df[(df['timestamp'] >= start_iso) & (df['pnl_usdt'].notna())]
                    session_wins = len(session_df[session_df['pnl_usdt'] > 0])
                    session_losses = len(session_df[session_df['pnl_usdt'] < 0])
                except Exception as e:
                    pass
            self.stats_labels['Ganadas (Sesión):'].config(text=str(session_wins))
            self.stats_labels['Avg Win:'].config(text=f"")
            self.stats_labels['Avg Loss:'].config(text=f"")
            self.stats_labels['Pérdidas (Sesión):'].config(text=str(session_losses))'''

code = code.replace(old_labels, new_labels)

with open('binance_bot_2.py', 'w', encoding='utf-8') as f:
    f.write(code)

print('[GUI ACTUALIZADA] Contadores de sesión listos y estadísticas globales reparadas.')
