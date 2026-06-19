import asyncio
import requests
import json
import os
import sys
import time
import hmac
import hashlib
import traceback
from datetime import datetime
from telegram import Bot
from telegram.request import HTTPXRequest
import httpx
import urllib3; urllib3.disable_warnings()

from config import TOKEN, FREE_CHAT, VIP_CHAT, REF_LINK, FREE_USERNAME, WALLET, VIP_LINK, BYBIT_API_KEY, BYBIT_API_SECRET, BYBIT_TRADE

SYMBOLS = ['BTCUSDT', 'ETHUSDT', 'SOLUSDT', 'XRPUSDT', 'DOGEUSDT', 'BNBUSDT', 'ADAUSDT', 'AVAXUSDT', 'LINKUSDT', 'DOTUSDT']

CHECK_INTERVAL = 300
STATE_FILE = r"C:\Users\1\screen-capture\market_state.json"
STATS_FILE = r"C:\Users\1\screen-capture\signal_stats.json"
LAST_CMD_FILE = r"C:\Users\1\screen-capture\last_update_id.txt"
PENDING_FILE = r"C:\Users\1\screen-capture\pending_payments.json"
MEMBERS_FILE = r"C:\Users\1\screen-capture\vip_members.json"
TRADE_FILE = r"C:\Users\1\screen-capture\trade_tracker.json"
TRADE_STATS_FILE = r"C:\Users\1\Desktop\trade_stats.txt"
PRICE_USDT = 50
TRIAL_DAYS = 30

TRADE_SIZE_USDT = 500
MIN_QTY = {
    'BTCUSDT': 0.001, 'ETHUSDT': 0.1, 'SOLUSDT': 0.1,
    'XRPUSDT': 1, 'DOGEUSDT': 10, 'BNBUSDT': 0.01,
    'ADAUSDT': 1, 'AVAXUSDT': 0.1, 'LINKUSDT': 0.1, 'DOTUSDT': 1
}

def lg(msg):
    print(f"[{datetime.now().strftime('%H:%M:%S')}] {msg}", flush=True)

async def _safe_send(bot, chat_id, msg):
    try:
        await bot.send_message(chat_id, msg)
    except Exception as e:
        lg(f"Send to {chat_id} failed: {e}")

_http = httpx.AsyncClient(timeout=15, verify=False)

async def _bb(endpoint, params=None):
    for attempt in range(3):
        try:
            r = await _http.get("https://api.bybit.com" + endpoint, params=params)
            d = r.json()
            if d.get('retCode') != 0:
                raise Exception(d.get('retMsg', 'error'))
            return d['result']
        except Exception:
            if attempt < 2:
                await asyncio.sleep(2)
            else:
                raise

async def _bb_get(endpoint, params=None):
    return await _bb(endpoint, params)

_server_time_offset = 0

async def _sync_time():
    global _server_time_offset
    try:
        r = await _http.get("https://api.bybit.com/v5/market/time")
        server_ms = int(r.json()['result']['timeNano'][:13])
        _server_time_offset = server_ms - int(time.time() * 1000)
    except:
        pass

def _server_time():
    return str(int(time.time() * 1000 + _server_time_offset))


async def _bybit_auth(endpoint, params=None, method="GET"):
    url = "https://api.bybit.com" + endpoint
    timestamp = _server_time()
    recv_window = "30000"
    if params is None:
        params = {}
    if method == "GET" and params:
        qs = "&".join(f"{k}={v}" for k, v in sorted(params.items()))
        url += "?" + qs
        body = qs
    elif method == "POST":
        body = json.dumps(params)
    else:
        body = ""
    sign_str = timestamp + BYBIT_API_KEY + recv_window + body
    signature = hmac.new(BYBIT_API_SECRET.encode(), sign_str.encode(), hashlib.sha256).hexdigest()
    headers = {
        "X-BAPI-API-KEY": BYBIT_API_KEY,
        "X-BAPI-TIMESTAMP": timestamp,
        "X-BAPI-SIGN": signature,
        "X-BAPI-RECV-WINDOW": recv_window,
        "Content-Type": "application/json",
    }
    for attempt in range(3):
        try:
            if method == "GET":
                r = await _http.get(url, headers=headers)
            else:
                r = await _http.post(url, headers=headers, data=body)
            d = r.json()
            if d.get('retCode') != 0:
                raise Exception(d.get('retMsg', 'error'))
            return d['result']
        except Exception:
            if attempt < 2:
                await asyncio.sleep(2)
            else:
                raise

_QTY_STEP = {}

async def get_qty_step(sym):
    if sym in _QTY_STEP:
        return _QTY_STEP[sym]
    try:
        info = await _bb_get("/v5/market/instruments-info", {"category": "linear", "symbol": sym})
        step = float(info['list'][0]['lotSizeFilter']['qtyStep'])
        _QTY_STEP[sym] = step
        return step
    except Exception:
        return 0.1

def get_qty_precision(price):
    if price > 1000: return 3
    elif price > 10: return 2
    elif price > 1: return 1
    else: return 0

async def _fmt_qty(qty, sym):
    step = await get_qty_step(sym)
    decimal_places = max(0, len(str(step).split('.')[-1]) if '.' in str(step) else 0)
    return f"{qty:.{decimal_places}f}"

async def set_leverage(sym, leverage):
    try:
        await _bybit_auth("/v5/position/set-leverage", {
            "category": "linear",
            "symbol": sym,
            "buyLeverage": str(leverage),
            "sellLeverage": str(leverage),
        }, "POST")
    except Exception as e:
        lg(f"Set leverage failed for {sym}: {e}")

async def clear_sl_tp(sym, side):
    try:
        posIdx = 1 if side == "LONG" else 2
        await _bybit_auth("/v5/position/trading-stop", {
            "category": "linear",
            "symbol": sym,
            "positionIdx": posIdx,
            "stopLoss": "0",
            "takeProfit": "0",
        }, "POST")
    except Exception as e:
        lg(f"Clear SL/TP failed for {sym}: {e}")

async def get_balance():
    try:
        wallet = await _bybit_auth("/v5/account/wallet-balance", {"accountType": "UNIFIED"})
        for acct in wallet.get('list', []):
            for coin_entry in acct.get('coin', []):
                if coin_entry.get('coin') == 'USDT':
                    available = float(coin_entry.get('availableToWithdraw', 0))
                    equity = float(acct.get('totalEquity', 0))
                    return equity, available
    except Exception as e:
        lg(f"Balance check err: {e}")
    return 0, 0

async def open_position(sym, side, qty, sl_price, tp_price, leverage=5):
    if not BYBIT_TRADE:
        return None
    await set_leverage(sym, leverage)
    existing = count_open_positions(sym)
    if existing > 0:
        await clear_sl_tp(sym, side)
    params = {
        "category": "linear",
        "symbol": sym,
        "side": "Buy" if side == "LONG" else "Sell",
        "orderType": "Market",
        "qty": await _fmt_qty(qty, sym),
        "positionIdx": 1 if side == "LONG" else 2,
    }
    if existing == 0:
        if sl_price:
            params["stopLoss"] = str(round(sl_price, get_precision(sl_price)))
        if tp_price:
            params["takeProfit"] = str(round(tp_price, get_precision(tp_price)))
    result = await _bybit_auth("/v5/order/create", params, "POST")
    lg(f"TRADE OPEN: {side} {sym} QTY={qty} SL={sl_price} TP={tp_price} LEV={leverage}x {'(DCA)' if existing > 0 else ''}")
    return result.get('orderId')

async def close_position(sym, side, qty):
    if not BYBIT_TRADE:
        return None
    params = {
        "category": "linear",
        "symbol": sym,
        "side": "Sell" if side == "LONG" else "Buy",
        "orderType": "Market",
        "qty": str(qty),
        "positionIdx": 1 if side == "LONG" else 2,
        "reduceOnly": True,
    }
    result = await _bybit_auth("/v5/order/create", params, "POST")
    lg(f"TRADE CLOSE: {side} {sym} QTY={qty}")
    return result.get('orderId')

def count_open_positions(sym):
    trades = load_trades()
    return sum(1 for t in trades if t['status'] == 'open' and (t['coin'] + 'USDT' == sym or t['coin'] == sym) and t.get('qty', 0) > 0)

def has_open_position(sym):
    return count_open_positions(sym) >= 3

def get_open_trade_qty(sym):
    trades = load_trades()
    for t in trades:
        if t['status'] == 'open' and (t['coin'] + 'USDT' == sym or t['coin'] == sym):
            if t.get('qty'):
                return t['qty']
    return None

async def get_indicators(sym):
    tkr = await _bb_get('/v5/market/tickers', {'category': 'linear', 'symbol': sym})
    t = tkr['list'][0]
    price = float(t['lastPrice'])
    change = float(t['price24hPcnt']) * 100
    volume = float(t['turnover24h'])
    h24 = float(t['highPrice24h'])
    l24 = float(t['lowPrice24h'])

    k1h = await _bb_get('/v5/market/kline', {'category': 'linear', 'symbol': sym, 'interval': '60', 'limit': 50})
    klist = k1h['list'][::-1]
    closes = [float(k[4]) for k in klist]
    vols = [float(k[5]) for k in klist]
    highs = [float(k[2]) for k in klist]
    lows = [float(k[3]) for k in klist]

    k15 = await _bb_get('/v5/market/kline', {'category': 'linear', 'symbol': sym, 'interval': '15', 'limit': 30})
    k15l = k15['list'][::-1]
    h15 = [float(k[2]) for k in k15l]
    l15 = [float(k[3]) for k in k15l]
    c15 = [float(k[4]) for k in k15l]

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

    trs = []
    for i in range(1, min(15, len(c15))):
        tr = max(h15[-i] - l15[-i], abs(h15[-i] - c15[-i-1]), abs(l15[-i] - c15[-i-1]))
        trs.append(tr)
    atr = sum(trs) / len(trs) if trs else price * 0.01
    # Minimum ATR: at least 1% of price so SL/TP are always meaningful
    atr = max(atr, price * 0.01)

    v4 = sum(vols[-4:])
    va4 = sum(vols) / len(vols) * 4
    vr = v4 / va4 if va4 > 0 else 1

    trend = 'BULL' if closes[-1] > ma20 > ma50 else ('BEAR' if closes[-1] < ma20 < ma50 else 'SIDE')

    return {
        'price': price, 'change': change, 'rsi': round(rsi, 1),
        'ma20': round(ma20, 2), 'ma50': round(ma50, 2),
        'trend': trend, 'vol_ratio': round(vr, 2),
        'volume': volume, 'atr': round(atr, 2),
        'support': round(min(lows[-24:]), 2),
        'resistance': round(max(highs[-24:]), 2),
        'high24': h24, 'low24': l24,
    }

def fprice(p):
    if p < 0.0001: return f"${p:.8f}"
    elif p < 0.01: return f"${p:.8f}"
    elif p < 1: return f"${p:.6f}"
    elif p < 100: return f"${p:.4f}"
    elif p < 10000: return f"${p:.2f}"
    else: return f"${p:,.0f}"

def fvol(v):
    if v > 1e9: return f"${v/1e9:.2f}B"
    elif v > 1e6: return f"${v/1e6:.1f}M"
    return f"${v:,.0f}"

def clean_name(sym):
    return sym.replace('USDT', '').replace('1000', '')

def get_precision(price):
    if price < 0.0001: return 8
    elif price < 0.01: return 8
    elif price < 1: return 6
    elif price < 100: return 4
    else: return 2

def calc_trade(price, atr, trend, rsi, change=0):
    prec = get_precision(price)
    min_atr = price * 0.005
    if atr < min_atr:
        atr = min_atr

    atr_pct = atr / price * 100
    if atr_pct < 0.5: leverage = 20
    elif atr_pct < 1: leverage = 15
    elif atr_pct < 2: leverage = 10
    elif atr_pct < 4: leverage = 5
    else: leverage = 3

    deposit = 1000
    risk_usd = deposit * 0.02
    sl_mult = 0.5
    sl_dist = atr * sl_mult
    pos_usd = risk_usd / sl_dist if sl_dist > 0 else 0

    if rsi <= 30:
        entry = round(price, prec)
        sl = round(price - atr * sl_mult, prec)
        tp1 = round(price + atr * 1.5, prec)
        tp2 = round(price + atr * 2.5, prec)
        tp3 = round(price + atr * 4, prec)
        if sl >= entry or tp1 <= entry:
            return None
        risk = entry - sl
        if risk <= 0:
            return None
        return {
            'side': 'LONG', 'entry': entry, 'sl': sl, 'tp1': tp1, 'tp2': tp2, 'tp3': tp3,
            'sl_pct': round(risk / entry * 100, 2),
            'tp1_pct': round((tp1 - entry) / entry * 100, 2),
            'tp2_pct': round((tp2 - entry) / entry * 100, 2),
            'tp3_pct': round((tp3 - entry) / entry * 100, 2),
            'rr1': round((tp1 - entry) / risk, 1),
            'rr2': round((tp2 - entry) / risk, 1),
            'rr3': round((tp3 - entry) / risk, 1),
            'leverage': leverage, 'pos_usd': round(pos_usd, 0),
            'trail_atr': 4.0, 'trail_tp_atr': 1.5,
        }

    elif rsi >= 70:
        entry = round(price, prec)
        sl = round(price + atr * sl_mult, prec)
        tp1 = round(price - atr * 1.5, prec)
        tp2 = round(price - atr * 2.5, prec)
        tp3 = round(price - atr * 4, prec)
        if sl <= entry or tp1 >= entry:
            return None
        risk = sl - entry
        if risk <= 0:
            return None
        return {
            'side': 'SHORT', 'entry': entry, 'sl': sl, 'tp1': tp1, 'tp2': tp2, 'tp3': tp3,
            'sl_pct': round(risk / entry * 100, 2),
            'tp1_pct': round((entry - tp1) / entry * 100, 2),
            'tp2_pct': round((entry - tp2) / entry * 100, 2),
            'tp3_pct': round((entry - tp3) / entry * 100, 2),
            'rr1': round((entry - tp1) / risk, 1),
            'rr2': round((entry - tp2) / risk, 1),
            'rr3': round((entry - tp3) / risk, 1),
            'leverage': leverage, 'pos_usd': round(pos_usd, 0),
            'trail_atr': 4.0, 'trail_tp_atr': 1.5,
        }
    return None

def build_signal(name, data, trade):
    p = fprice(data['price'])
    ch = data['change']
    s = "+" if ch >= 0 else ""
    return (
        f"Signal: {trade['side']} {name}\n\n"
        f"Entry: {p} ({s}{ch:.1f}%)\n"
        f"SL: {fprice(trade['sl'])} (-{trade['sl_pct']}%)\n"
        f"TP1: {fprice(trade['tp1'])} (+{trade['tp1_pct']}%)\n"
        f"TP2: {fprice(trade['tp2'])} (+{trade['tp2_pct']}%)\n\n"
        f"R/R: 1:{trade['rr1']} / 1:{trade['rr2']}\n"
        f"Плечо: {trade['leverage']}x | Объем: ~${trade['pos_usd']:.0f} (2% от $1000)\n"
        f"RSI: {data['rsi']} | ATR: {data['atr']}\n"
        f"Trend: {data['trend']} | Vol: {fvol(data['volume'])}\n"
        f"Support: {fprice(data['support'])} | Resist: {fprice(data['resistance'])}\n\n"
        f"Trade: {REF_LINK}\n"
        f"FREE until 12.06 | Then 50 USDT/mo"
    )

def build_signal_free(name, data, trade):
    p = fprice(data['price'])
    ch = data['change']
    s = "+" if ch >= 0 else ""
    return (
        f"SIGNAL: {trade['side']} {name}\n"
        f"Price: {p} ({s}{ch:.1f}%)\n"
        f"RSI: {data['rsi']} | Trend: {data['trend']}\n\n"
        f"Плечо: {trade['leverage']}x | 2% от депозита\n"
        f"Full signal with Entry/SL/TP in VIP\n"
        f"Pay 50 USDT to {WALLET} (TRC20)\n"
        f"Memo: your @username | Get link"
    )

def build_emergency(name, data, move_pct, direction):
    p = fprice(data['price'])
    trade = calc_trade(data['price'], data['atr'], data['trend'], data['rsi'], data.get('change', 0))
    lines = [
        f"EMERGENCY: {name} {direction}!",
        f"Move: {direction}{move_pct:.1f}% in 5 min",
        f"Price: {p}",
        f"RSI: {data['rsi']} | Trend: {data['trend']}",
    ]
    if trade:
        lines.append("")
        lines.append("Quick setup:")
        lines.append(f"Entry: {fprice(trade['entry'])}")
        lines.append(f"SL: {fprice(trade['sl'])}")
        lines.append(f"TP: {fprice(trade['tp1'])}")
    lines.append("")
    lines.append(REF_LINK)
    lines.append("FREE until 12.06 | Then 50 USDT/mo")
    return "\n".join(lines)

def build_top(data_list):
    lines = ["TOP-5 by Volume"]
    sorted_list = sorted(data_list, key=lambda x: x[1].get('volume', 0), reverse=True)
    for i, (sym, d) in enumerate(sorted_list[:5]):
        nm = clean_name(sym)
        ch = d['change']
        s = "+" if ch >= 0 else ""
        lines.append(f"{i+1}. {nm}: {fprice(d['price'])} ({s}{ch:.1f}%) RSI:{d['rsi']} {d['trend']}")
    lines.append("")
    lines.append(REF_LINK)
    return "\n".join(lines)

def build_coin_detail(name, data):
    d = data
    trade = calc_trade(d['price'], d['atr'], d['trend'], d['rsi'])
    lines = [
        f"{name} DETAIL",
        f"Price: {fprice(d['price'])}",
        f"24h: {d['change']:+.1f}% | High: {fprice(d['high24'])} | Low: {fprice(d['low24'])}",
        f"RSI: {d['rsi']} | MA20: {d['ma20']} | MA50: {d['ma50']}",
        f"Trend: {d['trend']} | Vol: {fvol(d['volume'])} ({d['vol_ratio']}x)",
        f"Support: {fprice(d['support'])} | Resist: {fprice(d['resistance'])}",
        f"ATR: {d['atr']}",
    ]
    if trade:
        lines.append(f"\nSuggested Trade:")
        lines.append(f"Side: {trade['side']}")
        lines.append(f"Entry: {fprice(trade['entry'])}")
        lines.append(f"SL: {fprice(trade['sl'])} | TP: {fprice(trade['tp1'])}")
    lines.append(f"\n{REF_LINK}")
    return "\n".join(lines)

def build_stats(stats):
    trades = load_trades()
    wins = sum(1 for t in trades if t['status'] == 'WIN')
    losses = sum(1 for t in trades if t['status'] == 'LOSS')
    trade_total = wins + losses
    if not stats:
        if trade_total == 0:
            return "No signals yet"
        return f"SIGNAL STATS (Total: 0)\nTrade Results: {wins}W / {losses}L"
    total = sum(s['count'] for s in stats.values())
    lines = [f"SIGNAL STATS (Total: {total})"]
    if trade_total > 0:
        wr = f"{(wins / trade_total * 100):.0f}%" if trade_total > 0 else "N/A"
        lines.append(f"Trades: {wins} Wins | {losses} Losses | WR: {wr}")
    for name, s in sorted(stats.items(), key=lambda x: x[1]['count'], reverse=True)[:10]:
        winrate = f"{s['wins']/s['count']*100:.0f}%" if s['count'] > 0 else "N/A"
        lines.append(f"{name}: {s['count']} signals | {s['wins']} wins | Winrate: {winrate}")
    return "\n".join(lines)

def build_status(data_dict):
    trades = load_trades()
    stats = load_stats()
    now = datetime.now()
    total = sum(s['count'] for s in stats.values())
    open_trades = [t for t in trades if t['status'] == 'open']
    closed = [t for t in trades if t['status'] in ('WIN', 'LOSS')]
    wins = sum(1 for t in closed if t['status'] == 'WIN')
    losses = sum(1 for t in closed if t['status'] == 'LOSS')
    wr = f"{(wins / (wins + losses) * 100):.0f}%" if wins + losses > 0 else "N/A"

    bulls = sum(1 for d in data_dict.values() if d['trend'] == 'BULL')
    bears = sum(1 for d in data_dict.values() if d['trend'] == 'BEAR')
    avg_rsi = sum(d['rsi'] for d in data_dict.values()) / len(data_dict) if data_dict else 0
    avg_vol = sum(d['vol_ratio'] for d in data_dict.values()) / len(data_dict) if data_dict else 0

    lines = ["STATUS\n"]
    lines.append(f"Time: {now.strftime('%H:%M %d.%m.%Y')}")
    lines.append(f"Signals today: {total} | Trades: {wins}W/{losses}L | WR: {wr}")
    lines.append(f"Market: {bulls}BULL {bears}BEAR | RSI:{avg_rsi:.0f} | Vol:{avg_vol:.1f}x")
    lines.append("")

    if open_trades:
        lines.append(f"Open positions ({len(open_trades)}):")
        for t in open_trades[:10]:
            sym = t['coin'] + 'USDT'
            try:
                cur = data_dict.get(sym) or data_dict.get(t['coin'])
                if cur:
                    cur_p = cur['price']
                    pnl = round((cur_p - t['entry']) / t['entry'] * 100, 2)
                    if t['side'] == 'SHORT':
                        pnl = -pnl
                    sgn = "+" if pnl >= 0 else ""
                    lines.append(f"  {t['coin']} {t['side']} Entry:{fprice(t['entry'])} Now:{fprice(cur_p)} ({sgn}{pnl}%)")
                else:
                    lines.append(f"  {t['coin']} {t['side']} Entry:{fprice(t['entry'])}")
            except:
                lines.append(f"  {t['coin']} {t['side']} Entry:{fprice(t['entry'])}")
    else:
        lines.append("No open positions")

    if closed:
        total_pnl = sum(t.get('result_pct', 0) for t in closed)
        sgn = "+" if total_pnl >= 0 else ""
        lines.append(f"\nClosed PnL: {sgn}{total_pnl:.1f}%")

    lines.append(f"\n{REF_LINK}")
    return "\n".join(lines)

def build_weekly(stats, data_list):
    total = sum(s['count'] for s in stats.values())
    lines = ["WEEKLY REPORT\n"]
    lines.append(f"Total signals this week: {total}")
    lines.append("")
    lines.append("Top coins by signals:")
    for name, s in sorted(stats.items(), key=lambda x: x[1]['count'], reverse=True)[:5]:
        lines.append(f"  {name}: {s['count']} signals")
    lines.append("")
    lines.append("Current market snapshot:")
    for sym, d in data_list[:10]:
        nm = clean_name(sym)
        ch = d['change']
        s = "+" if ch >= 0 else ""
        sig = " [BUY]" if d['trend'] == 'BULL' or d['rsi'] <= 35 else (" [SELL]" if d['trend'] == 'BEAR' or d['rsi'] >= 65 else "")
        lines.append(f"  {nm}: {fprice(d['price'])} ({s}{ch:.1f}%) RSI:{d['rsi']} {d['trend']}{sig}")
    lines.append(f"\nVIP: 50 USDT/month | {WALLET} (TRC20)")
    lines.append(f"Trade: {REF_LINK}")
    return "\n".join(lines)

def build_vip_daily(data_list):
    lines = ["VIP DAILY ANALYSIS\n"]
    bulls = sum(1 for _, d in data_list if d['trend'] == 'BULL')
    bears = sum(1 for _, d in data_list if d['trend'] == 'BEAR')
    oversold = sum(1 for _, d in data_list if d['rsi'] <= 35)
    overbought = sum(1 for _, d in data_list if d['rsi'] >= 65)
    vol_spike = sum(1 for _, d in data_list if d['vol_ratio'] >= 1.5)
    lines.append(f"Market: {bulls} bull / {bears} bear | OVS:{oversold} OVB:{overbought} | VolSpike:{vol_spike}")
    lines.append("")
    lines.append("Top opportunities:")
    for sym, d in sorted(data_list, key=lambda x: (x[1]['trend'] == 'BULL', x[1]['rsi'] <= 35, -x[1]['vol_ratio']), reverse=True)[:5]:
        nm = clean_name(sym)
        trade = calc_trade(d['price'], d['atr'], d['trend'], d['rsi'])
        ch = d['change']; s = "+" if ch >= 0 else ""
        if trade:
            lines.append(f"\n{trade['side']} {nm}: {fprice(d['price'])} ({s}{ch:.1f}%)")
            lines.append(f"  SL: {fprice(trade['sl'])} | TP1: {fprice(trade['tp1'])} | R/R: 1:{trade['rr1']}")
    lines.append(f"\nWALLET: {WALLET} (TRC20)")
    return "\n".join(lines)

def build_vip_evening(stats, data_list):
    total = sum(s['count'] for s in stats.values())
    lines = ["VIP EVENING STATS\n"]
    lines.append(f"Signals today: {total}")
    lines.append("")
    if stats:
        lines.append("By coin:")
        for name, s in sorted(stats.items(), key=lambda x: x[1]['count'], reverse=True)[:5]:
            lines.append(f"  {name}: {s['count']} signals")
    lines.append("")
    lines.append("Current leaders:")
    for sym, d in sorted(data_list, key=lambda x: x[1]['volume'], reverse=True)[:3]:
        nm = clean_name(sym)
        ch = d['change']; s = "+" if ch >= 0 else ""
        lines.append(f"  {nm}: {fprice(d['price'])} ({s}{ch:.1f}%) Vol:{fvol(d['volume'])}")
    lines.append(f"\nWALLET: {WALLET} (TRC20)")
    return "\n".join(lines)

def build_digest(title, data_list):
    lines = [f"{title}\n"]
    lines.append("Market snapshot:")
    for sym, d in data_list[:10]:
        nm = clean_name(sym)
        ch = d['change']
        s = "+" if ch >= 0 else ""
        sig = " [BUY]" if d['trend'] == 'BULL' or d['rsi'] <= 35 else (" [SELL]" if d['trend'] == 'BEAR' or d['rsi'] >= 65 else "")
        lines.append(f"  {nm}: {fprice(d['price'])} ({s}{ch:.1f}%) RSI:{d['rsi']} {d['trend']}{sig}")
    lines.append(f"\nVIP: {PRICE_USDT} USDT/month | {WALLET} (TRC20)")
    lines.append(f"Trade: {REF_LINK}")
    return "\n".join(lines)

def load_stats():
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return {}

def save_stats(stats):
    with open(STATS_FILE, 'w') as f:
        json.dump(stats, f)

def record_signal(name, trade):
    stats = load_stats()
    if name not in stats:
        stats[name] = {'count': 0, 'wins': 0}
    stats[name]['count'] += 1
    save_stats(stats)

def load_trades():
    if os.path.exists(TRADE_FILE):
        try:
            with open(TRADE_FILE, 'r') as f:
                return json.load(f)
        except:
            pass
    return []

def save_trades(trades):
    with open(TRADE_FILE, 'w') as f:
        json.dump(trades, f)

def track_trade(name, trade_data):
    trades = load_trades()
    trades.append({
        'coin': name,
        'side': trade_data['side'],
        'entry': trade_data['entry'],
        'sl': trade_data['sl'],
        'tp1': trade_data['tp1'],
        'tp2': trade_data['tp2'],
        'tp3': trade_data.get('tp3'),
        'timestamp': datetime.now().isoformat(),
        'status': 'open',
        'qty': trade_data.get('qty', 0),
        'order_id': trade_data.get('order_id', ''),
        'trail_atr': trade_data.get('trail_atr', 1.5),
        'trail_tp_atr': trade_data.get('trail_tp_atr', 1.0),
    })
    save_trades(trades)

def write_trade_stats(trades):
    now = datetime.now()
    date_str = now.strftime('%d.%m.%Y')
    wins = sum(1 for t in trades if t['status'] == 'WIN')
    losses = sum(1 for t in trades if t['status'] == 'LOSS')
    closed = wins + losses
    pending = sum(1 for t in trades if t['status'] == 'open')
    winrate = f"{(wins / closed * 100):.0f}%" if closed > 0 else "N/A"
    lines = [
        f"Trade Stats - {date_str}",
        f"Total: {closed} | Wins: {wins} | Losses: {losses} | WinRate: {winrate}",
    ]
    if pending > 0:
        lines.append(f"Pending: {pending} open trades")
    with open(TRADE_STATS_FILE, 'w') as f:
        f.write("\n".join(lines))

async def check_trades():
    try:
        trades = load_trades()
        if not trades:
            return
        modified = False
        for t in trades:
            if t['status'] != 'open':
                continue
            sym = t['coin'] + 'USDT'
            if t['coin'].startswith('1000'):
                sym = t['coin'] + 'USDT'
            try:
                info = await get_indicators(sym)
            except:
                continue
            price = info['price']
            atr = info['atr']
            side = t['side']

            if side == 'LONG':
                tp_trail_dist = t.get('trail_tp_atr', 1.0) * atr
                if not t.get('tp_trail_active'):
                    if price >= t['tp1'] and count_open_positions(sym) >= 3:
                        t['tp_trail_active'] = True
                        t['trail_tp'] = round(price - tp_trail_dist, get_precision(price))
                        if t['sl'] < t['entry'] * 1.006:
                            t['sl'] = round(t['entry'] * 1.006, get_precision(t['entry']))
                            lg(f"SL -> +0.6% at TP1: {t['coin']} LONG")
                        modified = True
                        lg(f"Trailing TP start: {t['coin']} LONG trailTP={fprice(t['trail_tp'])}")
                else:
                    new_tp = round(price - tp_trail_dist, get_precision(price))
                    if new_tp > t.get('trail_tp', 0):
                        t['trail_tp'] = new_tp
                        modified = True
                        lg(f"Trailing TP: {t['coin']} LONG trailTP -> {fprice(new_tp)}")

                if 'tp3' in t and price >= t['tp3']:
                    t['status'] = 'WIN'
                    t['tp_hit'] = 'TP3'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((price - t['entry']) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'LONG', t.get('qty', 0))
                    except: pass
                elif 'tp2' in t and price >= t['tp2']:
                    t['status'] = 'WIN'
                    t['tp_hit'] = 'TP2'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((price - t['entry']) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'LONG', t.get('qty', 0))
                    except: pass
                elif t.get('tp_trail_active') and price <= t.get('trail_tp', 0):
                    t['status'] = 'WIN'
                    t['tp_hit'] = 'TRAIL'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((price - t['entry']) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'LONG', t.get('qty', 0))
                    except: pass
                elif price <= t['sl']:
                    t['status'] = 'LOSS'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((price - t['entry']) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'LONG', t.get('qty', 0))
                    except: pass
            elif side == 'SHORT':
                tp_trail_dist = t.get('trail_tp_atr', 1.0) * atr
                if not t.get('tp_trail_active'):
                    if price <= t['tp1'] and count_open_positions(sym) >= 3:
                        t['tp_trail_active'] = True
                        t['trail_tp'] = round(price + tp_trail_dist, get_precision(price))
                        if t['sl'] > t['entry'] * 0.994:
                            t['sl'] = round(t['entry'] * 0.994, get_precision(t['entry']))
                            lg(f"SL -> +0.6% at TP1: {t['coin']} SHORT")
                        modified = True
                        lg(f"Trailing TP start: {t['coin']} SHORT trailTP={fprice(t['trail_tp'])}")
                else:
                    new_tp = round(price + tp_trail_dist, get_precision(price))
                    if new_tp < t.get('trail_tp', float('inf')):
                        t['trail_tp'] = new_tp
                        modified = True
                        lg(f"Trailing TP: {t['coin']} SHORT trailTP -> {fprice(new_tp)}")

                if 'tp3' in t and price <= t['tp3']:
                    t['status'] = 'WIN'
                    t['tp_hit'] = 'TP3'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((t['entry'] - price) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'SHORT', t.get('qty', 0))
                    except: pass
                elif 'tp2' in t and price <= t['tp2']:
                    t['status'] = 'WIN'
                    t['tp_hit'] = 'TP2'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((t['entry'] - price) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'SHORT', t.get('qty', 0))
                    except: pass
                elif t.get('tp_trail_active') and price >= t.get('trail_tp', float('inf')):
                    t['status'] = 'WIN'
                    t['tp_hit'] = 'TRAIL'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((t['entry'] - price) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'SHORT', t.get('qty', 0))
                    except: pass
                elif price >= t['sl']:
                    t['status'] = 'LOSS'
                    t['close_price'] = price
                    t['close_time'] = datetime.now().isoformat()
                    pct = round((t['entry'] - price) / t['entry'] * 100, 2)
                    t['result_pct'] = pct
                    modified = True
                    try: await close_position(sym, 'SHORT', t.get('qty', 0))
                    except: pass
        if modified:
            save_trades(trades)
            write_trade_stats(trades)
            closed = [t for t in trades if t['status'] in ('WIN', 'LOSS')]
            for t in closed[-3:]:
                coin = t['coin']
                side = t['side']
                entry = t['entry']
                status = t['status']
                pct = t.get('result_pct', 0)
                s = "+" if pct >= 0 else ""
                lg(f"Trade closed: {coin} {side} Entry ${entry} {s}{pct}% {status}")
    except Exception as e:
        lg(f"check_trades err: {e}")

# === PAYMENT / VIP ===
def load_pending():
    if os.path.exists(PENDING_FILE):
        with open(PENDING_FILE) as f:
            return json.load(f)
    return {}

def save_pending(p):
    with open(PENDING_FILE, 'w') as f:
        json.dump(p, f)

def load_members():
    if os.path.exists(MEMBERS_FILE):
        with open(MEMBERS_FILE) as f:
            return json.load(f)
    return {}

def save_members(m):
    with open(MEMBERS_FILE, 'w') as f:
        json.dump(m, f)

async def handle_dm(bot):
    try:
        updates = await asyncio.wait_for(bot.get_updates(timeout=3, allowed_updates=['message']), timeout=8)
        for u in updates:
            msg = u.message
            if not msg or not msg.text:
                continue
            text = msg.text.strip().lower()
            chat_id = msg.chat.id
            user = msg.from_user.username or str(msg.from_user.id)

            if text == '/start':
                await bot.send_message(chat_id,
                    "CryptoPost Bot / CryptoSniper\n\n"
                    "I post signals: @Cryptosniperallert (free) + VIP\n\n"
                    "/pay - get VIP access\n"
                    "/check - check payment status\n"
                    "/status - live market + open PnL\n"
                    "/help - commands\n\n"
                    "---\n"
                    "Я публикую сигналы: @Cryptosniperallert (бесплатно) + VIP\n\n"
                    "/pay - получить доступ в VIP\n"
                    "/check - проверить статус оплаты\n"
                    "/help - список команд")

            elif text == '/pay':
                pending = load_pending()
                # Check if already member
                members = load_members()
                uid = str(msg.from_user.id)
                if uid in members:
                    exp = members[uid].get('expires', '?')
                    await bot.send_message(chat_id, f"You already have VIP access until {exp}")
                    continue

                # Check if already pending
                if uid in pending:
                    await bot.send_message(chat_id,
                        "You already have a pending payment.\n"
                        f"Send exactly {pending[uid]['amount']} USDT to:\n"
                        f"`{WALLET}` (TRC20)", parse_mode='Markdown')
                    continue

                # Generate unique amount
                import random
                amount = round(PRICE_USDT + random.randint(1, 99) / 100, 2)
                pending[uid] = {
                    'amount': amount,
                    'username': user,
                    'time': datetime.now().isoformat(),
                    'chat_id': chat_id
                }
                save_pending(pending)

                await bot.send_message(chat_id,
                    f"VIP access / доступ в VIP\n\n"
                    f"Price: {amount} USDT\n"
                    f"Wallet: {WALLET} (TRC20)\n\n"
                    f"How to / Как оплатить:\n"
                    f"1. Send exactly {amount} USDT to the wallet\n"
                    f"2. Copy transaction ID (TXID)\n"
                    f"3. Send TXID here to this bot\n"
                    f"4. I will verify and send VIP link\n\n"
                    f"VIP includes / что входит:\n"
                    f"- Entry / точка входа\n"
                    f"- Stop-Loss / стоп-лосс\n"
                    f"- Take-Profit 1 & 2 / тейк-профит\n"
                    f"- Risk/Reward ratio\n"
                    f"- Support & Resistance\n\n"
                    f"Access: 30 days / дней",
                    parse_mode='HTML')

            elif text.startswith('/check'):
                pending = load_pending()
                uid = str(msg.from_user.id)
                if uid in pending:
                    p = pending[uid]
                    await bot.send_message(chat_id,
                        f"Your pending payment: {p['amount']} USDT\n"
                        f"Send TXID to verify")
                else:
                    await bot.send_message(chat_id, "No pending payment. Send /pay to start")

            elif len(text) >= 60:  # probably a TXID
                pending = load_pending()
                uid = str(msg.from_user.id)
                if uid in pending:
                    p = pending[uid]
                    p['txid'] = text
                    p['status'] = 'paid'
                    save_pending(pending)
                    
                    # Grant access
                    members = load_members()
                    exp_date = (datetime.now() + __import__('datetime').timedelta(days=TRIAL_DAYS)).strftime('%Y-%m-%d')
                    members[uid] = {
                        'username': p['username'],
                        'expires': exp_date,
                        'chat_id': chat_id
                    }
                    save_members(members)
                    
                    await bot.send_message(chat_id,
                        f"Payment received! Welcome to VIP!\n\n"
                        f"VIP link: {VIP_LINK}\n"
                        f"Access until: {exp_date}\n\n"
                        f"Use Stop-Loss always!\n\n"
                        f"---\n"
                        f"Оплата получена! Добро пожаловать в VIP!\n\n"
                        f"Ссылка: {VIP_LINK}\n"
                        f"Доступ до: {exp_date}\n\n"
                        f"Всегда ставь Stop-Loss!")

            elif text == '/ref':
                uid = str(msg.from_user.id)
                ref_link = f"https://t.me/CryptoSniper?ref={uid[:8]}"
                await bot.send_message(chat_id,
                    f"Your referral link:\n{ref_link}\n\n"
                    f"Share with 3 friends. When they join -\n"
                    f"you get 1 month VIP FREE\n\n"
                    f"---\n"
                    f"Твоя реферальная ссылка:\n{ref_link}\n\n"
                    f"Пригласи 3 друзей - получи VIP бесплатно")

    except Exception as e:
        pass

async def handle_commands(bot, data_dict):
    try:
        last_id = 0
        if os.path.exists(LAST_CMD_FILE):
            with open(LAST_CMD_FILE) as f:
                last_id = int(f.read().strip())

        updates = await asyncio.wait_for(
            bot.get_updates(offset=last_id + 1, timeout=3), timeout=8)

        for u in updates:
            last_id = u.update_id
            msg = u.channel_post
            if not msg or not msg.text:
                continue
            text = msg.text.strip().lower()

            if text.startswith('/top'):
                await bot.send_message(FREE_CHAT, build_top(list(data_dict.items())))

            elif text.startswith('/coin'):
                parts = text.split()
                if len(parts) > 1:
                    found = None
                    for s, d in data_dict.items():
                        if clean_name(s).lower() == parts[1].lower():
                            found = (clean_name(s), d)
                            break
                    if found:
                        await bot.send_message(FREE_CHAT, build_coin_detail(found[0], found[1]))
                    else:
                        await bot.send_message(FREE_CHAT, f"Coin '{parts[1]}' not tracked. Try /coin btc")

            elif text.startswith('/stats'):
                stats = load_stats()
                await bot.send_message(FREE_CHAT, build_stats(stats))

            elif text.startswith('/status'):
                await bot.send_message(FREE_CHAT, build_status(data_dict))

            elif text.startswith('/help'):
                await bot.send_message(FREE_CHAT,
                    "Commands:\n"
                    "/top - Top-5 by volume\n"
                    "/coin btc - Coin detail + trade\n"
                    "/stats - Signal statistics\n"
                    "/status - Live market + open PnL\n"
                    "/help - This message")

        with open(LAST_CMD_FILE, 'w') as f:
            f.write(str(last_id))

    except Exception as e:
        pass

async def main():
    request_obj = HTTPXRequest(connect_timeout=30, read_timeout=30, write_timeout=30); bot = Bot(TOKEN, request=request_obj)
    prev_state = {}
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, 'r') as f:
                prev_state = json.load(f)
        except:
            pass

    signal_count_hour = 0
    last_hour_reset = datetime.now().hour
    last_digest_day = -1
    digest_morning_sent = False
    digest_day_sent = False
    digest_evening_sent = False
    digest_weekly_sent = False
    vip_daily_sent = False
    vip_evening_sent = False
    last_promo_hour = -1
    last_cmd_check = 0

    lg("CryptoPost 3.0 starting")
    await _sync_time()
    try:
        await _safe_send(bot, FREE_CHAT,
            "CryptoPost 3.0\n\n"
            "Exchange: Bybit | 24 coins\n\n"
            "FREE until 12.06 | Then 50 USDT/month\n"
            "VIP: full Entry/SL/TP/RR\n"
            f"Pay: {WALLET} (TRC20)\n\n"
            "Commands: /top /coin /stats /status /help")
    except Exception as e:
        lg(f"Startup msg failed (Telegram unreachable): {e}")
    lg("Started")

    while True:
        try:
            now = datetime.now()
            await check_trades()
            hour = now.hour
            minute = now.minute

            if hour != last_hour_reset:
                signal_count_hour = 0
                last_hour_reset = hour

            if now.day != last_digest_day:
                digest_morning_sent = False
                digest_day_sent = False
                digest_evening_sent = False
                digest_weekly_sent = False
                vip_daily_sent = False
                vip_evening_sent = False
                last_digest_day = now.day
                # Reset daily stats for VIP evening
                save_stats({})

            current_state = {}
            async def _fetch_one(sym):
                try:
                    return sym, await get_indicators(sym)
                except:
                    return sym, None
            results = await asyncio.gather(*[_fetch_one(sym) for sym in SYMBOLS])
            for sym, data in results:
                if data is not None:
                    current_state[sym] = data

            if not current_state:
                await asyncio.sleep(CHECK_INTERVAL)
                continue

            lg(f"Fetched {len(current_state)}/{len(SYMBOLS)}")

            if current_state:
                bulls = sum(1 for d in current_state.values() if d['trend'] == 'BULL')
                bears = sum(1 for d in current_state.values() if d['trend'] == 'BEAR')
                avg_rsi = sum(d['rsi'] for d in current_state.values()) / len(current_state)
                avg_vol = sum(d['vol_ratio'] for d in current_state.values()) / len(current_state)
                lg(f"  BULL:{bulls} BEAR:{bears} | Avg RSI:{avg_rsi:.0f} | Vol:{avg_vol:.1f}x | Signals:{signal_count_hour}")

            if prev_state:
                for sym in SYMBOLS:
                    if sym not in current_state or sym not in prev_state:
                        continue
                    cur = current_state[sym]
                    prev = prev_state[sym]
                    name = clean_name(sym)
                    if has_open_position(name):
                        continue
                    go = False

                    if prev['rsi'] > 30 and cur['rsi'] <= 30: go = True
                    elif prev['rsi'] < 70 and cur['rsi'] >= 70: go = True

                    if not go and 'price' in prev:
                        move = abs(cur['price'] - prev['price']) / prev['price'] * 100
                        if move >= 3:
                            direction = "UP" if cur['price'] > prev['price'] else "DOWN"
                            await _safe_send(bot, FREE_CHAT, build_emergency(name, cur, move, direction))
                            await _safe_send(bot, VIP_CHAT, build_emergency(name, cur, move, direction))
                            go = True
                            trade = calc_trade(cur['price'], cur['atr'], cur['trend'], cur['rsi'], cur['change'])
                            if trade:
                                if BYBIT_TRADE:
                                    try:
                                        raw_qty = TRADE_SIZE_USDT / cur['price']
                                        step = await get_qty_step(sym)
                                        qty = round(raw_qty / step) * step
                                        decimal_places = max(0, len(str(step).split('.')[-1]) if '.' in str(step) else 0)
                                        qty = round(qty, decimal_places)
                                        min_q = MIN_QTY.get(sym, 0.1)
                                        qty = max(qty, min_q)
                                        if qty > 0:
                                            oid = await open_position(sym, trade['side'], qty, trade['sl'], trade['tp1'], trade['leverage'])
                                            trade['qty'] = qty
                                            trade['order_id'] = str(oid) if oid else ''
                                            track_trade(name, trade)
                                    except Exception as e:
                                        lg(f"Emergency trade err [{sym}]: {e}")
                            signal_count_hour += 1
                            continue

                    if go:
                        trade = calc_trade(cur['price'], cur['atr'], cur['trend'], cur['rsi'], cur['change'])
                        if trade:
                            await _safe_send(bot, VIP_CHAT, build_signal(name, cur, trade))
                            await _safe_send(bot, FREE_CHAT, build_signal_free(name, cur, trade))
                            record_signal(name, trade)
                            if BYBIT_TRADE:
                                try:
                                    raw_qty = TRADE_SIZE_USDT / cur['price']
                                    step = await get_qty_step(sym)
                                    qty = round(raw_qty / step) * step
                                    decimal_places = max(0, len(str(step).split('.')[-1]) if '.' in str(step) else 0)
                                    qty = round(qty, decimal_places)
                                    min_q = MIN_QTY.get(sym, 0.1)
                                    qty = max(qty, min_q)
                                    if qty > 0:
                                        oid = await open_position(sym, trade['side'], qty, trade['sl'], trade['tp1'], trade['leverage'])
                                        trade['qty'] = qty
                                        trade['order_id'] = str(oid) if oid else ''
                                        track_trade(name, trade)
                                except Exception as e:
                                    lg(f"Auto-trade open err [{sym} {trade['side']} qty=~{TRADE_SIZE_USDT / cur['price']:.3f}]: {e}")
                            signal_count_hour += 1

            items = list(current_state.items())

            if hour == 9 and minute < 5 and not digest_morning_sent:
                await _safe_send(bot, FREE_CHAT, build_digest("MORNING DIGEST", items[:15]))
                await _safe_send(bot, VIP_CHAT, build_digest("MORNING DIGEST", items[:15]))
                digest_morning_sent = True

            if hour == 15 and minute < 5 and not digest_day_sent:
                await _safe_send(bot, FREE_CHAT, build_digest("DAY REPORT", items[:15]))
                await _safe_send(bot, VIP_CHAT, build_digest("DAY REPORT", items[:15]))
                digest_day_sent = True

            if hour == 21 and minute < 5 and not digest_evening_sent:
                await _safe_send(bot, FREE_CHAT, build_digest("EVENING REPORT", items[:15]))
                await _safe_send(bot, VIP_CHAT, build_digest("EVENING REPORT", items[:15]))
                digest_evening_sent = True

            # Sunday weekly report
            if now.weekday() == 6 and hour == 21 and minute < 5 and not digest_weekly_sent:
                stats = load_stats()
                await _safe_send(bot, FREE_CHAT, build_weekly(stats, items))
                await _safe_send(bot, VIP_CHAT, build_weekly(stats, items))
                digest_weekly_sent = True

            # VIP daily analysis 10:00
            if hour == 10 and minute < 5 and not vip_daily_sent:
                await _safe_send(bot, VIP_CHAT, build_vip_daily(items))
                vip_daily_sent = True

            # VIP promo every 6 hours in free channel
            if hour % 6 == 0 and minute < 2 and hour != last_promo_hour:
                await _safe_send(bot, FREE_CHAT,
                    f"Want full Entry/SL/TP/RR?\n\n"
                    f"VIP: {PRICE_USDT} USDT/month\n"
                    f"DM @NewCriptoPost_bot and send /pay\n"
                    f"Wallet: {WALLET} (TRC20)\n\n"
                    f"FREE until 12.06 - then paid only\n\n"
                    f"---\n\n"
                    f"Referral: invite 3 friends = 1 month VIP FREE\n"
                    f"DM @NewCriptoPost_bot /ref to get your link\n\n"
                    f"Как получить полные сигналы?\n\n"
                    f"1. Напиши боту @NewCriptoPost_bot\n"
                    f"2. Отправь команду /pay\n"
                    f"3. Бот выдаст уникальную сумму для оплаты\n"
                    f"4. Переведи ровно эту сумму USDT (TRC20)\n"
                    f"   на кошелёк: {WALLET}\n"
                    f"5. Пришли боту TXID транзакции\n"
                    f"6. Бот пришлёт ссылку на VIP канал\n\n"
                    f"Что в VIP: точка входа, стоп-лосс,\n"
                    f"тейк-профит, R/R, поддержка/сопротивление\n\n"
                    f"Цена: {PRICE_USDT} USDT/мес | Бесплатно до 12.06")
                last_promo_hour = hour

            # VIP evening stats 22:00
            if hour == 22 and minute < 5 and not vip_evening_sent:
                stats = load_stats()
                await _safe_send(bot, VIP_CHAT, build_vip_evening(stats, items))
                vip_evening_sent = True

            if now.timestamp() - last_cmd_check > 30:
                await handle_commands(bot, current_state)
                await handle_dm(bot)
                last_cmd_check = now.timestamp()

            with open(STATE_FILE, 'w') as f:
                json.dump(current_state, f)
            prev_state = current_state

        except KeyboardInterrupt:
            break
        except Exception as e:
            lg(f"Loop err: {e}")
            lg(traceback.format_exc())
            await asyncio.sleep(10)

        await asyncio.sleep(CHECK_INTERVAL)

asyncio.run(main())




