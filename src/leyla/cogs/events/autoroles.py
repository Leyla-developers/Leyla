from __future__ import annotations

from typing import TYPE_CHECKING

import discord
from discord.ext import commands

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class AutoRoles(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot


    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        autoroles = self.bot.config.db.guilds.autoroles
        if await autoroles.count_documents({"guild": member.guild.id}) == 0:
            return

        data = await autoroles.find_one({"guild": member.guild.id})
        roles = data.get('roles') if data is not None else None
        if not isinstance(roles, list):
            return

        for role in roles:
            if not isinstance(role, int):
                continue

            guild_role = member.guild.get_role(role)
            if guild_role is None:
                continue

            try:
                await member.add_roles(guild_role)
            except commands.RoleNotFound:
                await autoroles.update_one({"guild": member.guild.id}, {"$pull": {"roles": role}})


async def setup(bot: Leyla) -> None:
    await bot.add_cog(AutoRoles(bot))
