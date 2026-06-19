import json

with open(r"C:\Users\1\screen-capture\trade_tracker.json") as f:
    trades = json.load(f)

if isinstance(trades, list):
    trades = {str(i): t for i, t in enumerate(trades)}

deposit = 1000
risk_pct = 0.02  # 2% per trade
leverage = 5

total_pnl = 0
wins_pnl = 0
losses_pnl = 0
w_count = 0
l_count = 0

print(f"Starting deposit: ${deposit}")
print(f"Risk per trade: {risk_pct*100}% (${deposit*risk_pct})")
print(f"Leverage: {leverage}x")
print()

results = []
for tid, t in trades.items():
    if t.get("status") in ("WIN", "LOSS"):
        entry = t.get("entry", 0)
        sl = t.get("sl", 0)
        side = t.get("side", "LONG")
        status = t.get("status")
        coin = t.get("coin", tid)

        if not entry or not sl:
            continue

        # SL distance %
        if side == "LONG":
            sl_dist_pct = (entry - sl) / entry * 100
        else:
            sl_dist_pct = (sl - entry) / entry * 100

        if sl_dist_pct <= 0:
            continue

        # Position size: risk / sl_distance
        risk_usd = deposit * risk_pct
        position_usd = risk_usd / (sl_dist_pct / 100)
        position_with_lev = position_usd * leverage

        if status == "WIN":
            tp1 = t.get("tp1", entry * 1.015)  # est 1.5% if no data
            if side == "LONG":
                gain_pct = (tp1 - entry) / entry * 100
            else:
                gain_pct = (entry - tp1) / entry * 100
            pnl = position_with_lev * (gain_pct / 100)
            w_count += 1
            wins_pnl += pnl
        else:
            pnl = -risk_usd * leverage  # loss = risk * leverage
            l_count += 1
            losses_pnl += abs(pnl)

        total_pnl += pnl
        results.append((coin, side, sl_dist_pct, pnl, status))

# Sort by PnL
results.sort(key=lambda x: x[3], reverse=True)

print(f"{'Trade':>5} {'Coin':6s} {'Side':5s} {'SL%':>6s} {'PnL':>8s} {'Result'}")
print("-" * 45)
for i, (coin, side, sl_dist, pnl, status) in enumerate(results[:15]):
    print(f"  {i+1:>3}  {coin[:6]:6s} {side:5s} {sl_dist:>5.1f}% {'+' if pnl>0 else ''}{pnl:.1f}  {status}")

if len(results) > 15:
    print(f"  ... and {len(results)-15} more trades")

print()
print("=" * 45)
print("RESULTS")
print("=" * 45)
print(f"Wins: {w_count} (total profit: +{wins_pnl:.1f})")
print(f"Losses: {l_count} (total loss: -{losses_pnl:.1f})")
print(f"Net PnL: {total_pnl:+.1f}")
print(f"Final balance: {deposit + total_pnl:.1f}")
print(f"ROI: {total_pnl/deposit*100:+.1f}%")

if total_pnl > 0:
    print(f"\nIf trading with $1000, profit would be: +{total_pnl:.0f}")
else:
    print(f"\nIf trading with $1000, loss would be: {total_pnl:.0f}")
