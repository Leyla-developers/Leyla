from __future__ import annotations

from string import digits
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Counter(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    async def rename_counter(self, member: discord.Member) -> None:
        """Обновить цифру участников в названии канала-счётчика."""
        counter = self.bot.config.db.guilds.counter
        if await counter.count_documents({"_id": member.guild.id}) == 0:
            return

        data = await counter.find_one({"_id": member.guild.id})
        channel_id = data.get("channel") if data is not None else None
        channel = self.bot.get_channel(channel_id) if isinstance(channel_id, int) else None

        if not isinstance(channel, discord.TextChannel):
            return

        channel_digits = ''.join([i for i in channel.name if i in digits])
        modified_name = channel.name.replace(channel_digits, str(len(member.guild.members)))

        await channel.edit(name=modified_name)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        await self.rename_counter(member)

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        await self.rename_counter(member)


async def setup(bot: Leyla) -> None:
    await bot.add_cog(Counter(bot))
