import json
t = json.load(open(r'C:\Users\1\screen-capture\trade_tracker.json'))
open_trades = [x for x in t if x['status'] == 'open']
print(f'Open trades: {len(open_trades)}')
for x in open_trades:
    print(f"  {x['coin']} {x['side']} qty={x['qty']} opened={x['timestamp'][:16]}")
print(f'Total trades in file: {len(t)}')
