import asyncio
from telegram import Bot

from config import TOKEN

async def main():
    bot = Bot(TOKEN)
    me = await bot.get_me()
    print(f"Bot: @{me.username} - OK")
    
    updates = await bot.get_updates()
    print(f"Updates: {len(updates)}")
    
    for u in updates:
        msg = u.channel_post or u.message
        if msg:
            chat = msg.chat
            print(f"\nChat ID: {chat.id}")
            print(f"Title: {chat.title}")
            print(f"Type: {chat.type}")
            print(f"Text: {msg.text[:50] if msg.text else 'N/A'}")
    
    if not updates:
        print("\nNo updates found.")
        print("Send ANY message in your Telegram channel, then run this again.")

asyncio.run(main())
