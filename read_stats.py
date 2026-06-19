import json

with open(r"C:\Users\1\screen-capture\trade_tracker.json") as f:
    trades = json.load(f)

if isinstance(trades, list):
    trades = {str(i): t for i, t in enumerate(trades)}
else:
    trades = trades

open_trades = [k for k, v in trades.items() if v.get("status") == "open"]
closed = [k for k, v in trades.items() if v.get("status") != "open"]
wins = [k for k, v in trades.items() if v.get("status") == "WIN"]
losses = [k for k, v in trades.items() if v.get("status") == "LOSS"]

print(f"Total trades: {len(trades)}")
print(f"Open: {len(open_trades)}")
print(f"Wins: {len(wins)}")
print(f"Losses: {len(losses)}")

total_closed = len(wins) + len(losses)
if total_closed > 0:
    print(f"WinRate: {len(wins)/total_closed*100:.0f}%")
print()

print("Closed trades:")
for k, v in trades.items():
    if v.get("status") != "open":
        side = v.get("side", "?")
        entry = v.get("entry", "?")
        sl = v.get("sl", "?")
        tp1 = v.get("tp1", "?")
        status = v.get("status", "?")
        print(f"  {k}: {side} Entry={entry} SL={sl} TP1={tp1} -> {status}")

if open_trades:
    print(f"\nOpen positions ({len(open_trades)}):")
    for k in open_trades[:5]:
        v = trades[k]
        print(f"  {k}: {v.get('side','?')} Entry={v.get('entry','?')} SL={v.get('sl','?')}")
