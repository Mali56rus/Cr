import discord
import asyncio
import requests
import json
import os
import time
from datetime import datetime
import urllib3; urllib3.disable_warnings()

from config import DISCORD_TOKEN, DISCORD_CHANNEL, REF_LINK, WALLET

SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'DOGEUSDT', 'BNBUSDT', 'ADAUSDT', 'AVAXUSDT', 'LINKUSDT', 'DOTUSDT']

STATE_FILE = r"C:\Users\1\screen-capture\discord_state.json"
CHECK_INTERVAL = 300

def bb(endpoint, params=None):
    for attempt in range(3):
        try:
            r = requests.get("https://api.bybit.com" + endpoint, params=params, timeout=15, verify=False)
            d = r.json()
            if d.get('retCode') != 0:
                raise Exception(d.get('retMsg'))
            return d['result']
        except Exception as e:
            if attempt < 2:
                time.sleep(2)
            else:
                raise

def get_indicators_sync(sym):
    tkr = bb('/v5/market/tickers', {'category': 'linear', 'symbol': sym})
    t = tkr['list'][0]
    price = float(t['lastPrice'])
    change = float(t['price24hPcnt']) * 100
    k1h = bb('/v5/market/kline', {'category': 'linear', 'symbol': sym, 'interval': '60', 'limit': 50})
    klist = k1h['list'][::-1]
    closes = [float(k[4]) for k in klist]
    vols = [float(k[5]) for k in klist]
    ma20 = sum(closes[-20:]) / 20
    ma50 = sum(closes[-50:]) / 50
    gains, losses = [], []
    for i in range(1, 15):
        diff = closes[-15+i] - closes[-16+i]
        gains.append(max(diff, 0))
        losses.append(max(-diff, 0))
    ag = sum(gains) / 14
    al = sum(losses) / 14
    rsi = 100 - 100/(1 + ag/al) if al > 0 else 100
    v4 = sum(vols[-4:])
    va4 = sum(vols) / len(vols) * 4
    vr = v4 / va4 if va4 > 0 else 1
    trend = 'BULL' if closes[-1] > ma20 > ma50 else ('BEAR' if closes[-1] < ma20 < ma50 else 'SIDE')
    return {'price': price, 'change': change, 'rsi': round(rsi,1), 'ma20': round(ma20,2), 'ma50': round(ma50,2), 'trend': trend, 'vol_ratio': round(vr,2), 'volume': float(t['turnover24h'])}

async def get_indicators(sym):
    return await asyncio.to_thread(get_indicators_sync, sym)

def fprice(p):
    if p < 1: return f"${p:.6f}"
    elif p < 100: return f"${p:.4f}"
    elif p < 10000: return f"${p:.2f}"
    else: return f"${p:,.0f}"

class CryptoBot(discord.Client):
    def __init__(self):
        intents = discord.Intents.default()
        intents.message_content = True
        super().__init__(intents=intents)
        self.prev_state = {}
        self.signal_count = 0
        self.last_hour = -1
        self.last_digest_day = -1
        self.morning = False
        self.day = False
        self.evening = False
        self.last_promo = -1

    async def on_ready(self):
        print(f"Discord bot: {self.user}")
        ch = self.get_channel(DISCORD_CHANNEL)
        if ch:
            await ch.send(
                "**CryptoSniper Discord Bot**\n"
                "Exchange: Bybit | 20 coins\n"
                "Signals every 5 min | Digests at 9/15/21 MSK\n\n"
                f"VIP: {WALLET} (TRC20)"
            )
        self.bg_task = self.loop.create_task(self.market_loop())

    async def market_loop(self):
        await asyncio.sleep(10)
        ch = self.get_channel(DISCORD_CHANNEL)
        if not ch: return

        if os.path.exists(STATE_FILE):
            try:
                with open(STATE_FILE) as f:
                    self.prev_state = json.load(f)
            except: pass

        while True:
            try:
                now = datetime.now()
                h, m = now.hour, now.minute

                if h != self.last_hour:
                    self.signal_count = 0
                    self.last_hour = h
                if now.day != self.last_digest_day:
                    self.morning = self.day = self.evening = False
                    self.last_digest_day = now.day

                current_state = {}
                results = await asyncio.gather(
                    *(get_indicators(sym) for sym in SYMBOLS),
                    return_exceptions=True
                )
                for sym, result in zip(SYMBOLS, results):
                    if not isinstance(result, Exception):
                        current_state[sym] = result

                if current_state and self.prev_state:
                    for sym in SYMBOLS:
                        if sym not in current_state or sym not in self.prev_state:
                            continue
                        cur = current_state[sym]
                        prev = self.prev_state[sym]
                        name = sym.replace('USDT', '')
                        go = False
                        if prev['rsi'] > 30 and cur['rsi'] <= 30: go = True
                        elif prev['rsi'] < 70 and cur['rsi'] >= 70: go = True
                        elif prev['trend'] != 'BULL' and cur['trend'] == 'BULL': go = True
                        elif prev['trend'] != 'BEAR' and cur['trend'] == 'BEAR': go = True
                        elif prev.get('vol_ratio', 0) < 0.7 and cur['vol_ratio'] >= 0.7 and abs(cur['change']) > 1: go = True
                        elif prev['rsi'] < 30 and cur['rsi'] >= 30: go = True
                        elif prev.get('ma20', 0) < prev.get('ma50', 0) and cur['ma20'] > cur['ma50']: go = True
                        elif prev.get('ma20', 999) > prev.get('ma50', 999) and cur['ma20'] < cur['ma50']: go = True

                        if cur.get('vol_ratio', 0) < 0.7:
                            go = False

                        if 'price' in prev:
                            move = abs(cur['price'] - prev['price']) / prev['price'] * 100
                            if move >= 3:
                                d = "UP" if cur['price'] > prev['price'] else "DOWN"
                                await ch.send(f"**EMERGENCY: {name} {d}!** {move:.1f}% in 5 min\nPrice: {fprice(cur['price'])}")

                        if go:
                            chg = cur['change']; s = "+" if chg >= 0 else ""
                            side = "LONG" if cur['trend'] == 'BULL' or cur['rsi'] <= 35 else "SHORT"
                            await ch.send(
                                f"**SIGNAL: {side} {name}**\n"
                                f"Price: {fprice(cur['price'])} ({s}{chg:.1f}%)\n"
                                f"RSI: {cur['rsi']} | Trend: {cur['trend']} | Vol: {cur['vol_ratio']}x\n"
                                f"Full signals in Telegram VIP\n"
                                f"{REF_LINK}"
                            )
                            self.signal_count += 1

                if current_state:
                    bulls = sum(1 for d in current_state.values() if d['trend'] == 'BULL')
                    bears = sum(1 for d in current_state.values() if d['trend'] == 'BEAR')
                    avg_rsi = sum(d['rsi'] for d in current_state.values()) / len(current_state)
                    avg_vol = sum(d['vol_ratio'] for d in current_state.values()) / len(current_state)
                    print(f"[{datetime.now().strftime('%H:%M:%S')}] BULL:{bulls} BEAR:{bears} | RSI:{avg_rsi:.0f} | Vol:{avg_vol:.1f}x | Signals:{self.signal_count}/10")

                items = sorted(current_state.items(), key=lambda x: x[1]['volume'], reverse=True)

                if h == 9 and m < 5 and not self.morning:
                    lines = ["**MORNING DIGEST**"]
                    for sym, d in items[:10]:
                        nm = sym.replace('USDT', ''); ch = d['change']; s = "+" if ch>=0 else ""
                        lines.append(f"{nm}: {fprice(d['price'])} ({s}{ch:.1f}%) RSI:{d['rsi']} {d['trend']}")
                    lines.append(f"\n{REF_LINK}")
                    await ch.send("\n".join(lines))
                    self.morning = True

                if h == 15 and m < 5 and not self.day:
                    lines = ["**DAY REPORT**"]
                    for sym, d in items[:10]:
                        nm = sym.replace('USDT', ''); ch = d['change']; s = "+" if ch>=0 else ""
                        lines.append(f"{nm}: {fprice(d['price'])} ({s}{ch:.1f}%) RSI:{d['rsi']} {d['trend']}")
                    await ch.send("\n".join(lines))
                    self.day = True

                if h == 21 and m < 5 and not self.evening:
                    lines = ["**EVENING REPORT**"]
                    for sym, d in items[:10]:
                        nm = sym.replace('USDT', ''); ch = d['change']; s = "+" if ch>=0 else ""
                        sig = " BUY" if d['trend']=='BULL' or d['rsi']<=35 else (" SELL" if d['trend']=='BEAR' or d['rsi']>=65 else "")
                        lines.append(f"{nm}: {fprice(d['price'])} ({s}{ch:.1f}%) RSI:{d['rsi']} {d['trend']}{sig}")
                    await ch.send("\n".join(lines))
                    self.evening = True

                # VIP promo every 6h
                if h % 6 == 0 and m < 2 and h != self.last_promo:
                    signal_ch = self.get_channel(DISCORD_CHANNEL)
                    if signal_ch:
                        await signal_ch.send(
                            f"**VIP ACCESS**\n\n"
                            f"Full signals: Entry, Stop-Loss, Take-Profit, R/R\n"
                            f"Price: 50 USDT/month\n\n"
                            f"How to join:\n"
                            f"1. Send 50 USDT to: `{WALLET}` (TRC20)\n"
                            f"2. Open a ticket in #chat with TXID\n"
                            f"3. Get **VIP** role and access to #vip\n\n"
                            f"Questions? DM @NewCriptoPost_bot in Telegram /pay"
                        )
                    self.last_promo = h

                with open(STATE_FILE, 'w') as f:
                    json.dump(current_state, f)
                self.prev_state = current_state

            except Exception as e:
                print(f"Loop: {e}")

            await asyncio.sleep(CHECK_INTERVAL)

    async def on_message(self, message):
        if message.author.bot: return
        txt = message.content.strip().lower()
        if txt == '!top':
            if os.path.exists(STATE_FILE):
                with open(STATE_FILE) as f:
                    state = json.load(f)
                items = sorted(state.items(), key=lambda x: x[1]['volume'], reverse=True)[:5]
                lines = ["**TOP-5 by Volume**"]
                for i, (sym, d) in enumerate(items):
                    nm = sym.replace('USDT', ''); ch = d['change']; s = "+" if ch>=0 else ""
                    lines.append(f"{i+1}. {nm}: {fprice(d['price'])} ({s}{ch:.1f}%) RSI:{d['rsi']} {d['trend']}")
                await message.channel.send("\n".join(lines))
        elif txt == '!help':
            await message.channel.send("Commands: !top | !help")

client = CryptoBot()
client.run(DISCORD_TOKEN)


