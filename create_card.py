import cv2
import numpy as np
import json
import os
from datetime import datetime

OUT_DIR = r"C:\Users\1\Desktop"
IMG_FILE = os.path.join(OUT_DIR, "signal_card.png")
STATE_FILE = r"C:\Users\1\screen-capture\market_state.json"

def fprice(p):
    if p < 1: return f"${p:.6f}"
    elif p < 100: return f"${p:.4f}"
    elif p < 10000: return f"${p:.2f}"
    else: return f"${p:,.0f}"

# Load data from running bot
with open(STATE_FILE) as f:
    state = json.load(f)

target_coins = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'DOGEUSDT', 'XRPUSDT', 'SUIUSDT', 'BNBUSDT', 'ADAUSDT']
data = []
for sym in target_coins:
    if sym in state:
        d = state[sym]
        data.append((sym.replace('USDT',''), d['price'], d['change'], d['rsi'], d['trend'], d.get('vol_ratio',1)))

# Create image 800x(90+80*rows)
rows = len(data)
img = np.zeros((90 + rows*80 + 60, 800, 3), dtype=np.uint8)
img[:] = (15, 15, 25)

# Header
cv2.rectangle(img, (0, 0), (800, 70), (25, 25, 45), -1)
cv2.putText(img, "CryptoSniper - Market Report", (20, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 255, 255), 2)
cv2.putText(img, datetime.now().strftime("%d.%m.%Y %H:%M"), (560, 45), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150,150,150), 1)

y = 90
for name, price, change, rsi, trend, vr in data:
    color = (20, 50, 30) if change >= 0 else (50, 20, 20)
    cv2.rectangle(img, (20, y), (780, y+70), color, -1)
    cv2.rectangle(img, (22, y+2), (778, y+68), (40, 40, 60), 1)
    
    cv2.putText(img, name, (40, y+30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2)
    cv2.putText(img, fprice(price), (160, y+30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255,255,255), 2)
    
    ch_color = (0, 255, 100) if change >= 0 else (255, 80, 80)
    cv2.putText(img, f"{change:+.1f}%", (320, y+30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, ch_color, 2)
    
    rsi_color = (255,200,50) if rsi < 30 else ((255,100,100) if rsi > 70 else (200,200,200))
    cv2.putText(img, f"RSI:{rsi}", (430, y+30), cv2.FONT_HERSHEY_SIMPLEX, 0.6, rsi_color, 1)
    
    t_color = (0,255,150) if trend=='BULL' else ((255,80,80) if trend=='BEAR' else (150,150,150))
    cv2.putText(img, trend, (550, y+30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, t_color, 2)
    
    signal = "BUY" if trend=='BULL' or rsi<=35 else ("SELL" if trend=='BEAR' or rsi>=65 else "WAIT")
    sig_color = (0,255,0) if signal=='BUY' else ((255,50,50) if signal=='SELL' else (150,150,150))
    cv2.putText(img, signal, (660, y+30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, sig_color, 2)
    
    y += 80

# Footer
cv2.rectangle(img, (0, y), (800, y+60), (25, 25, 45), -1)
cv2.putText(img, "t.me/Cryptosniperallert  |  discord.gg/m6kwXXfPU5", (30, y+22), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (180,180,180), 1)
cv2.putText(img, "FREE until 12.06  |  VIP: 50 USDT/mo", (30, y+42), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (150,150,150), 1)

cv2.imwrite(IMG_FILE, img)
print(f"Card saved to desktop: signal_card.png ({img.shape[1]}x{img.shape[0]})")
