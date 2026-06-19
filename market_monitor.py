import requests
import json
import time
import os
from datetime import datetime

OUT_DIR = r"C:\Users\1\screen-capture"
SIGNAL_FILE = os.path.join(OUT_DIR, "market_signals.txt")
STATE_FILE = os.path.join(OUT_DIR, "market_state.json")

SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'SUIUSDT', 'XRPUSDT']
INTERVAL = 300  # 5 minutes

print(f"[{datetime.now().strftime('%H:%M:%S')}] Monitor started")
print(f"Watching: {', '.join(SYMBOLS)}")
print(f"Check every: {INTERVAL}s (5 min)")
print(f"Signals -> {SIGNAL_FILE}")

# Load previous state
prev_state = {}
if os.path.exists(STATE_FILE):
    try:
        with open(STATE_FILE, 'r') as f:
            prev_state = json.load(f)
    except:
        pass

def notify_windows(title, body):
    """Send Windows toast notification via PowerShell"""
    ps_cmd = f'''
    [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime] > $null
    $template = [Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent([Windows.UI.Notifications.ToastTemplateType]::ToastText02)
    $textNodes = $template.GetElementsByTagName('text')
    $textNodes.Item(0).AppendChild($template.CreateTextNode("{title}")) > $null
    $textNodes.Item(1).AppendChild($template.CreateTextNode("{body}")) > $null
    $notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier("Market Monitor")
    $notification = [Windows.UI.Notifications.ToastNotification]::new($template)
    $notifier.Show($notification)
    '''
    try:
        os.system(f'powershell -Command "{ps_cmd}"')
    except:
        pass

def log_signal(symbol, signal_type, details):
    timestamp = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    msg = f"[{timestamp}] {signal_type} | {symbol} | {details}"
    print(msg)
    with open(SIGNAL_FILE, 'a', encoding='utf-8') as f:
        f.write(msg + '\n')
    # Also save to "latest_signal.txt" for quick check
    with open(os.path.join(OUT_DIR, "latest_signal.txt"), 'w', encoding='utf-8') as f:
        f.write(f"{msg}\n")
    # Windows notification
    notify_windows(f"Market: {symbol} {signal_type}", details[:100])

while True:
    try:
        current_state = {}
        
        for sym in SYMBOLS:
            # Get 24h ticker
            ticker = requests.get(f'https://fapi.binance.com/fapi/v1/ticker/24hr?symbol={sym}', timeout=10).json()
            price = float(ticker['lastPrice'])
            change = float(ticker['priceChangePercent'])
            volume = float(ticker['quoteVolume'])
            
            # Get klines for indicators
            klines = requests.get(f'https://fapi.binance.com/fapi/v1/klines?symbol={sym}&interval=1h&limit=50', timeout=10).json()
            closes = [float(k[4]) for k in klines]
            volumes = [float(k[5]) for k in klines]
            
            # Calculate indicators
            ma20 = sum(closes[-20:]) / 20
            ma50 = sum(closes[-50:]) / 50
            curr = closes[-1]
            
            # RSI 14
            gains, losses = [], []
            for i in range(1, 15):
                diff = closes[-15+i] - closes[-16+i]
                gains.append(max(diff, 0))
                losses.append(max(-diff, 0))
            avg_g = sum(gains) / 14
            avg_l = sum(losses) / 14
            rsi = 100 - 100/(1 + (avg_g/avg_l)) if avg_l > 0 else 100
            
            # Volume trend
            vol_4h = sum(volumes[-4:])
            vol_avg_4h = sum(volumes) / len(volumes) * 4
            vol_ratio = vol_4h / vol_avg_4h if vol_avg_4h > 0 else 1
            
            current_state[sym] = {
                'price': price,
                'change': change,
                'rsi': round(rsi, 1),
                'ma_trend': 'bull' if curr > ma20 > ma50 else ('bear' if curr < ma20 < ma50 else 'side'),
                'vol_ratio': round(vol_ratio, 2),
                'volume': volume
            }
            
            # Check for signals (compare with previous state)
            prev = prev_state.get(sym, {})
            if prev:
                name = sym.replace('USDT', '')
                
                # RSI crossover signals
                prev_rsi = prev.get('rsi', 50)
                if prev_rsi < 30 and rsi >= 30:
                    log_signal(name, 'RSI OVERSOLD EXIT', f'RSI вышел из перепроданности {prev_rsi:.1f}->{rsi:.1f}, цена ${price:.2f}, изм {change:+.1f}%')
                elif prev_rsi > 70 and rsi <= 70:
                    log_signal(name, 'RSI OVERBOUGHT EXIT', f'RSI вышел из перекупленности {prev_rsi:.1f}->{rsi:.1f}, цена ${price:.2f}, изм {change:+.1f}%')
                elif prev_rsi > 30 and rsi <= 30:
                    log_signal(name, 'RSI OVERSOLD', f'RSI вошёл в перепроданность {prev_rsi:.1f}->{rsi:.1f}, цена ${price:.2f}')
                elif prev_rsi < 70 and rsi >= 70:
                    log_signal(name, 'RSI OVERBOUGHT', f'RSI вошёл в перекупленность {prev_rsi:.1f}->{rsi:.1f}, цена ${price:.2f}, изм {change:+.1f}%')
                
                # MA trend change
                prev_trend = prev.get('ma_trend', 'side')
                cur_trend = current_state[sym]['ma_trend']
                if prev_trend != 'bull' and cur_trend == 'bull':
                    log_signal(name, 'MA BULLISH', f'MA20>MA50 бычий тренд начался. Цена ${price:.2f}, MA20=${ma20:.2f}, MA50=${ma50:.2f}')
                elif prev_trend != 'bear' and cur_trend == 'bear':
                    log_signal(name, 'MA BEARISH', f'MA20<MA50 медвежий тренд начался. Цена ${price:.2f}, MA20=${ma20:.2f}, MA50=${ma50:.2f}')
                
                # Volume spike (>50% increase)
                prev_vol = prev.get('vol_ratio', 1)
                if prev_vol < 1.3 and vol_ratio >= 1.5:
                    log_signal(name, 'VOL SPIKE', f'Резкий рост объёма! В {vol_ratio:.1f}x выше среднего. Цена ${price:.2f}, изм {change:+.1f}%')
                
                # Big price move (>5% since last check)
                prev_price = prev.get('price', price)
                price_move = abs(price - prev_price) / prev_price * 100
                if price_move >= 5:
                    direction = 'UP' if price > prev_price else 'DOWN'
                    log_signal(name, f'BIG MOVE {direction}', f'Движение {price_move:.1f}% за 5 мин! ${prev_price:.2f} -> ${price:.2f}')
        
        # Save state
        with open(STATE_FILE, 'w') as f:
            json.dump(current_state, f)
        prev_state = current_state
        
        time.sleep(INTERVAL)
        
    except KeyboardInterrupt:
        print("\nMonitor stopped.")
        break
    except Exception as e:
        print(f"Error: {e}")
        time.sleep(30)
