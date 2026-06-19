import requests, time, sys

def bb(ep, params=None):
    r = requests.get('https://api.bybit.com' + ep, params=params, timeout=15)
    return r.json()['result']

coins = [
    'BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'DOGEUSDT',
    'SUIUSDT', 'BNBUSDT', 'ADAUSDT', 'AVAXUSDT', 'LINKUSDT',
    'DOTUSDT', 'NEARUSDT', 'TONUSDT', 'INJUSDT', 'PEPEUSDT',
]

print("Fetching...", flush=True)
results = []

for sym in coins:
    try:
        tkr = bb('/v5/market/tickers', {'category': 'linear', 'symbol': sym})
        t = tkr['list'][0]
        price = float(t['lastPrice'])
        change = float(t['price24hPcnt']) * 100

        kln = bb('/v5/market/kline', {'category': 'linear', 'symbol': sym, 'interval': '60', 'limit': 50})
        klist = kln['list'][::-1]
        closes = [float(k[4]) for k in klist]
        vols = [float(k[5]) for k in klist]

        ma20 = sum(closes[-20:]) / 20
        ma50 = sum(closes[-50:]) / 50

        gains, losses = [], []
        for i in range(1, 15):
            diff = closes[-15+i] - closes[-16+i]
            gains.append(max(diff, 0))
            losses.append(max(-diff, 0))
        sum_g = sum(gains) / 14
        sum_l = sum(losses) / 14
        rsi = 100 - 100/(1 + sum_g/sum_l) if sum_l > 0 else 100

        v4 = sum(vols[-4:])
        va4 = sum(vols) / len(vols) * 4
        vr = v4 / va4 if va4 > 0 else 1

        trend = 'BULL' if closes[-1] > ma20 > ma50 else ('BEAR' if closes[-1] < ma20 < ma50 else 'SIDE')

        results.append((sym.replace('USDT', ''), price, change, rsi, trend, vr))
    except Exception as e:
        results.append((sym.replace('USDT', ''), 0, 0, 50, 'ERR', 0))

# Sort: most interesting first (BULL + low RSI, then BEAR + high RSI)
def score(r):
    nm, p, ch, rsi, trend, vr = r
    if trend == 'BULL' and rsi <= 35: return 1
    if trend == 'BULL': return 2
    if trend == 'BEAR' and rsi >= 65: return 3
    if rsi <= 30: return 4
    if rsi >= 70: return 5
    return 9

results.sort(key=score)

print(f"{'COIN':<8s} {'PRICE':>12s} {'24h':>7s} {'RSI':>4s} {'TREND':5s} {'VOL':>5s}")
print('-' * 55)
for nm, price, change, rsi, trend, vr in results:
    if price < 1: ps = f'${price:.6f}'
    elif price < 100: ps = f'${price:.3f}'
    elif price < 10000: ps = f'${price:.2f}'
    else: ps = f'${price:,.0f}'
    print(f'{nm:<8s} {ps:>12s} {change:>+6.1f}% {rsi:>4.0f} {trend:5s} {vr:>4.1f}x', flush=True)

print()
print('=== BEST LONG SETUPS ===')
for nm, price, change, rsi, trend, vr in results:
    if trend == 'BULL' or rsi <= 35:
        why = []
        if trend == 'BULL': why.append('MA bullish')
        if rsi <= 35: why.append('RSI oversold')
        if vr >= 1.5: why.append('Volume spike')
        print(f'  {nm}: {", ".join(why) if why else "weak"}')

print()
print('=== BEST SHORT SETUPS ===')
for nm, price, change, rsi, trend, vr in results:
    if trend == 'BEAR' or rsi >= 65:
        why = []
        if trend == 'BEAR': why.append('MA bearish')
        if rsi >= 65: why.append('RSI overbought')
        print(f'  {nm}: {", ".join(why) if why else "weak"}')
