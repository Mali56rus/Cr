import discord

from config import DISCORD_TOKEN as TOKEN

class InviteBot(discord.Client):
    async def on_ready(self):
        guild = self.guilds[0]
        for ch in guild.text_channels:
            try:
                invite = await ch.create_invite(max_age=0, max_uses=0, reason="Permanent invite")
                print(f"Invite: {invite.url}")
                break
            except:
                continue
        await self.close()

intents = discord.Intents.default()
client = InviteBot(intents=intents)
client.run(TOKEN)
