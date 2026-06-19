import json
from datetime import datetime

TRACKER = r"C:\Users\1\screen-capture\trade_tracker.json"
trades = json.load(open(TRACKER))
for t in trades:
    if t['status'] == 'open':
        t['status'] = 'CLOSED_STALE'
        t['close_time'] = datetime.now().isoformat()
json.dump(trades, open(TRACKER, 'w'), indent=2)
print("All open trades closed.")
