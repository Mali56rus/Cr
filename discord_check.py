import discord

from config import DISCORD_TOKEN as TOKEN

class CheckBot(discord.Client):
    async def on_ready(self):
        guild = self.guilds[0]
        print(f"Server: {guild.name}")
        for ch in guild.text_channels:
            print(f"  #{ch.name} (ID: {ch.id}) | Category: {ch.category.name if ch.category else 'None'}")
        await self.close()

intents = discord.Intents.default()
client = CheckBot(intents=intents)
client.run(TOKEN)
