import json
from datetime import datetime, timedelta

TRACKER = r"C:\Users\1\screen-capture\trade_tracker.json"
trades = json.load(open(TRACKER))
cutoff = datetime.now() - timedelta(hours=8)

stale = 0
for t in trades:
    if t['status'] == 'open':
        try:
            ts = datetime.fromisoformat(t['timestamp'])
        except:
            ts = datetime.now()
        if ts < cutoff:
            t['status'] = 'CLOSED_STALE'
            t['close_time'] = datetime.now().isoformat()
            stale += 1
            print(f"CLOSED: {t['coin']} {t['side']} opened {t['timestamp'][:16]}")

json.dump(trades, open(TRACKER, 'w'), indent=2)
open_now = len([t for t in trades if t['status'] == 'open'])
print(f"\nClosed {stale}. {open_now} still open.")
