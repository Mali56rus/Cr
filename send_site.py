import asyncio
from telegram import Bot

async def main():
    from config import TOKEN; b = Bot(TOKEN)
    with open(r"C:\Users\1\Desktop\index.html", "rb") as f:
        msg = await b.send_document(-1003979761768, f, filename="CryptoSniper.html")
    print(f"File sent. Link: https://t.me/Cryptosniperallert/{msg.message_id}")

asyncio.run(main())
