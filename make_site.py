import asyncio
from telegram import Bot

from config import TOKEN

async def main():
    b = Bot(TOKEN)
    
    # Send the HTML file to Telegram to get a file_id
    with open(r"C:\Users\1\Desktop\index.html", "rb") as f:
        msg = await b.send_document(-1003979761768, f, filename="index.html")
    
    file_id = msg.document.file_id
    file_info = await b.get_file(file_id)
    
    # The file path can be used to construct a public URL
    url = f"https://t.me/Cryptosniperallert/{msg.message_id}"
    
    print(f"Site URL: {url}")
    print(f"File ID: {file_id}")
    print(f"File path: {file_info.file_path}")

asyncio.run(main())
