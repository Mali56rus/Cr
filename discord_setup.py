import discord
import asyncio

from config import DISCORD_TOKEN as TOKEN

class SetupBot(discord.Client):
    async def on_ready(self):
        guild = self.guilds[0]
        
        # Create invite
        for ch in guild.text_channels:
            invite = await ch.create_invite(max_age=0, max_uses=0)
            print(f"Invite: {invite.url}")
            break
        
        # Create channels structure
        existing = {ch.name: ch for ch in guild.channels}
        
        if 'signals' not in existing:
            cat = await guild.create_category('CRYPTO SIGNALS')
            await guild.create_text_channel('signals', category=cat, topic='Trading signals 24/7')
            await guild.create_text_channel('discussion', category=cat, topic='Chat & questions')
            await guild.create_text_channel('vip-lounge', category=cat, topic='VIP members only')
            print("Channels created")
        
        print("Server ID:", guild.id)
        await self.close()

intents = discord.Intents.default()
client = SetupBot(intents=intents)
client.run(TOKEN)
