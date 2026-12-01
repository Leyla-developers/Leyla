from __future__ import annotations

import random
from datetime import timedelta
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class CapsLockAutoMod(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if len(message.content) == 0:
            return

        if message.guild is None:
            return

        percent = (sum(1 for i in message.content if i.isupper()) / len(message.content)) * 100

        automod = self.bot.config.db.guilds.automod
        if await automod.count_documents({"_id": message.guild.id}) == 0:
            return

        data = await automod.find_one({"_id": message.guild.id})
        if data is None:
            return

        if message.author.bot:
            return

        threshold = data.get('percent')
        if not isinstance(threshold, (int, float)) or percent < threshold:
            return

        if data.get('admin_ignore'):
            return

        member = message.author
        if not isinstance(member, discord.Member):
            return

        # settings пишет action либо строкой ('ban'/'warn'),
        # либо для тайм-аута — {"timeout": {"duration": секунды}}
        match data.get('action'):
            case "warn":
                await self.bot.config.db.moderation.warns.insert_one({"guild": message.guild.id, "member": member.id, "reason": "Выключи caps lock! | (Автомодерация)", "warn_id": random.randint(10000, 99999)})

            case "ban":
                await member.ban(reason="Caps lock")

            case {'timeout': {'duration': duration}} if isinstance(duration, int):
                await member.timeout(timedelta(seconds=duration))

            case _:
                pass

        warning = data.get('message')
        if isinstance(warning, str) and warning:
            await message.channel.send(view=ui_message(warning))

        await message.delete()


async def setup(bot: Leyla) -> None:
    await bot.add_cog(CapsLockAutoMod(bot))
