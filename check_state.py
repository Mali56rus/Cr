import json, asyncio
from telegram import Bot

# Check state file
try:
    with open(r'C:\Users\1\screen-capture\market_state.json') as f:
        state = json.load(f)
    print(f"State has {len(state)} coins")
    for sym in list(state.keys())[:3]:
        d = state[sym]
        print(f"  {sym}: price={d['price']} rsi={d['rsi']} trend={d['trend']}")
except Exception as e:
    print(f"State error: {e}")

# Send test signal
async def test():
    from config import TOKEN; b = Bot(TOKEN)
    await b.send_message(-1003979761768, "TEST: bot alive. Signals will appear when triggers fire.\nRSI, MA, volume being monitored.")
    print("Test sent")

asyncio.run(test())
