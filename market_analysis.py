import requests
import json

# Fetch top USDT futures tickers from Binance
url = "https://fapi.binance.com/fapi/v1/ticker/24hr"
resp = requests.get(url, timeout=10)
data = resp.json()

# Filter only USDT pairs, get top by volume
usdt_pairs = [d for d in data if d['symbol'].endswith('USDT')]
usdt_pairs.sort(key=lambda x: float(x['quoteVolume']), reverse=True)

print("=" * 70)
print("  ТОП-15 МОНЕТ ПО ОБЪЁМУ ЗА 24ч (Binance Futures)")
print("=" * 70)
print(f"{'Монета':<12} {'Цена':>10} {'24ч изм':>8} {'Объём USDT':>14} {'Макс':>10} {'Мин':>10}")
print("-" * 70)

top = usdt_pairs[:15]
for d in top:
    symbol = d['symbol'].replace('USDT', '')
    price = float(d['lastPrice'])
    change = float(d['priceChangePercent'])
    volume = float(d['quoteVolume'])
    high = float(d['highPrice'])
    low = float(d['lowPrice'])
    
    # Format with appropriate precision
    if price < 1:
        p_str = f"${price:.6f}"
    elif price < 100:
        p_str = f"${price:.3f}"
    else:
        p_str = f"${price:.2f}"
    
    # Volume in millions/billions
    if volume > 1e9:
        v_str = f"${volume/1e9:.2f}B"
    elif volume > 1e6:
        v_str = f"${volume/1e6:.1f}M"
    else:
        v_str = f"${volume:.0f}"
    
    arrow = "GREEN" if change > 0 else "RED"
    print(f"{symbol:<12} {p_str:>10} {arrow}{change:>+7.1f}% {v_str:>14} {high:<10.2f} {low:<10.2f}")

print("-" * 70)

# Quick analysis
print("\n" + "=" * 70)
print("  БЫСТРЫЙ АНАЛИЗ")
print("=" * 70)

# Klines for top coins - get last 4h candles for simple MA crossover
for d in top[:5]:
    symbol = d['symbol']
    kurl = f"https://fapi.binance.com/fapi/v1/klines?symbol={symbol}&interval=1h&limit=50"
    try:
        kresp = requests.get(kurl, timeout=10)
        klines = kresp.json()
        closes = [float(k[4]) for k in klines]
        
        # Simple MA
        ma20 = sum(closes[-20:]) / 20
        ma50 = sum(closes[-50:]) / 50
        current = closes[-1]
        
        # RSI 14 simplified
        gains = []
        losses = []
        for i in range(1, 15):
            diff = closes[-15+i] - closes[-16+i]
            if diff > 0:
                gains.append(diff)
                losses.append(0)
            else:
                gains.append(0)
                losses.append(abs(diff))
        avg_gain = sum(gains) / 14 if gains else 0
        avg_loss = sum(losses) / 14 if losses else 0
        if avg_loss == 0:
            rsi = 100
        else:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
        
        # Volume trend (last 4h vs avg)
        volumes = [float(k[5]) for k in klines]
        vol_last4 = sum(volumes[-4:])
        vol_avg4 = sum(volumes) / len(volumes) * 4
        
        # Signal
        signals = []
        if current > ma20 > ma50:
            signals.append(">> MA бычий тренд")
        elif current < ma20 < ma50:
            signals.append("<< MA медвежий тренд")
        else:
            signals.append("-- MA неопределен")
        
        if rsi > 70:
            signals.append("OVB RSI перекуплен")
        elif rsi < 30:
            signals.append("OVS RSI перепродан")
        else:
            signals.append(f"  RSI нейтрален ({rsi:.0f})")
        
        if vol_last4 > vol_avg4 * 1.3:
            signals.append("VOL Объем растет")
        elif vol_last4 < vol_avg4 * 0.7:
            signals.append("VOL Объем падает")
        
        name = symbol.replace('USDT', '')
        change_pct = float(d['priceChangePercent'])
        print(f"\n--- {name} (${current:.2f}, 24ч: {change_pct:+.1f}%) ---")
        for s in signals:
            print(f"  {s}")
            
    except Exception as e:
        print(f"\n{name}: ошибка {e}")

print("\n" + "=" * 70)
print("  ВАЖНО: Это данные, а не совет. Решение за тобой.")
print("=" * 70)
