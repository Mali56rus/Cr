import asyncio
from telegram import Bot

async def main():
    from config import TOKEN; bot = Bot(TOKEN)
    link = await bot.create_chat_invite_link(-1003911179077, member_limit=0)
    print(f"VIP invite link: {link.invite_link}")

asyncio.run(main())
