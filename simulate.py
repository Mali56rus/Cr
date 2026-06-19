import json, requests, time, os, sys

SYMBOLS = ["BTCUSDT", "ETHUSDT", "SOLUSDT", "DOGEUSDT", "XRPUSDT", "SUIUSDT", "BNBUSDT", "ADAUSDT", "LINKUSDT", "DOTUSDT"]
STATE_FILE = r"C:\Users\1\screen-capture\market_state.json"
REPORT_FILE = r"C:\Users\1\Desktop\signal_report.txt"

def bb(ep, params=None):
    r = requests.get("https://api.bybit.com" + ep, params=params, timeout=15)
    return r.json()["result"]

def fp(p):
    if p < 1: return "$" + str(round(p, 6))
    elif p < 100: return "$" + str(round(p, 4))
    elif p < 10000: return "$" + str(round(p, 2))
    else: return "$" + str(int(p))

print("Fetching market data...", flush=True)
current = {}
for sym in SYMBOLS:
    try:
        tkr = bb("/v5/market/tickers", {"category": "linear", "symbol": sym})["list"][0]
        k1h = bb("/v5/market/kline", {"category": "linear", "symbol": sym, "interval": "60", "limit": 50})["list"][::-1]
        closes = [float(k[4]) for k in k1h]
        vols = [float(k[5]) for k in k1h]
        price = float(tkr["lastPrice"])
        change = float(tkr["price24hPcnt"]) * 100
        volume = float(tkr["turnover24h"])
        ma20 = sum(closes[-20:]) / 20
        ma50 = sum(closes[-50:]) / 50
        gains, losses = [], []
        for i in range(1, 15):
            diff = closes[-15+i] - closes[-16+i]
            gains.append(max(diff, 0)); losses.append(max(-diff, 0))
        rsi = 100 - 100/(1 + (sum(gains)/14)/(sum(losses)/14)) if sum(losses) > 0 else 100
        v4 = sum(vols[-4:]); va4 = sum(vols) / len(vols) * 4; vr = v4 / va4 if va4 > 0 else 1
        trend = "BULL" if closes[-1] > ma20 > ma50 else ("BEAR" if closes[-1] < ma20 < ma50 else "SIDE")
        current[sym] = {"price": price, "change": change, "rsi": round(rsi,1), "trend": trend, "vol_ratio": round(vr,2), "volume": volume}
        time.sleep(1)
    except Exception as e:
        print(f"  {sym}: {str(e)[:50]}", flush=True)

prev = {}
if os.path.exists(STATE_FILE):
    with open(STATE_FILE) as f:
        try: prev = json.load(f)
        except: pass

lines = []
lines.append("=" * 60)
lines.append("CRYPTOSNIPER - MARKET REPORT " + time.strftime("%d.%m.%Y %H:%M"))
lines.append("=" * 60)
lines.append("")
lines.append("CURRENT MARKET:")
lines.append("-" * 50)
for sym in SYMBOLS:
    if sym in current:
        d = current[sym]; nm = sym.replace("USDT", "")
        ch = d["change"]; s = "+" if ch >= 0 else ""
        sig = "BUY" if d["trend"]=="BULL" or d["rsi"]<=35 else ("SELL" if d["trend"]=="BEAR" or d["rsi"]>=65 else "WAIT")
        lines.append(f"{nm:6s} {fp(d['price']):>12s} {s}{ch:>5.1f}% RSI:{d['rsi']:>5.0f} {d['trend']:4s} {sig}")

if prev and current:
    found = 0
    lines.append("")
    lines.append("SIGNALS THIS CYCLE:")
    for sym in SYMBOLS:
        if sym in current and sym in prev:
            cur = current[sym]; prv = prev[sym]; nm = sym.replace("USDT", "")
            txt = None
            if prv["rsi"] > 30 and cur["rsi"] <= 30: txt = f"LONG {nm} - RSI oversold ({prv['rsi']}->{cur['rsi']})"
            elif prv["rsi"] < 70 and cur["rsi"] >= 70: txt = f"SHORT {nm} - RSI overbought"
            elif prv["trend"] != "BULL" and cur["trend"] == "BULL": txt = f"LONG {nm} - MA bullish"
            elif prv["trend"] != "BEAR" and cur["trend"] == "BEAR": txt = f"SHORT {nm} - MA bearish"
            elif prv.get("vol_ratio",1)<1.5 and cur["vol_ratio"]>=1.5: txt = f"ALERT {nm} - Vol spike {cur['vol_ratio']}x"
            if txt:
                found += 1
                lines.append(f"  {txt} at {fp(cur['price'])}")
    if found == 0:
        lines.append("  No signals triggered in this cycle")

report = "\n".join(lines)
with open(REPORT_FILE, "w", encoding="utf-8") as f:
    f.write(report)
print(report)
print(f"\nSaved to: {REPORT_FILE}")
