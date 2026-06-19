import asyncio
from telegram import Bot
import sys

async def test():
    from config import TOKEN; b = Bot(TOKEN)
    try:
        m = await b.send_message(chat_id=-1003979761768, text="test message")
        print(f"OK: msg_id={m.message_id}")
    except Exception as e:
        print(f"ERROR: {e}")

asyncio.run(test())
sys.stdout.flush()
