from __future__ import annotations

from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class TriggerEvent(commands.Cog):

    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.guild is None:
            return

        db = self.bot.config.db.guilds.trigger
        if await db.count_documents({"guild": message.guild.id, "trigger_message": message.content.lower()}) == 0:
            return

        if message.author.bot:
            return

        data = await db.find_one({"guild": message.guild.id, "trigger_message": message.content.lower()})
        response = data.get('response') if data is not None else None

        if isinstance(response, str):
            await message.channel.send(view=ui_message(response))


async def setup(bot: Leyla) -> None:
    await bot.add_cog(TriggerEvent(bot))
