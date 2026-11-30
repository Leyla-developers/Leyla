import discord
from discord.ext import commands


class TriggerEvent(commands.Cog):

    def __init__(self, bot):
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message):
        db = self.bot.config.DB
        if await db.trigger.count_documents({"guild": message.guild.id, "trigger_message": message.content.lower()}) == 0:
            return

        if message.author.bot:
            return

        data = await db.trigger.find_one({"guild": message.guild.id, "trigger_message": message.content.lower()})

        await message.channel.send(data['response'])


async def setup(bot):
    await bot.add_cog(TriggerEvent(bot))
