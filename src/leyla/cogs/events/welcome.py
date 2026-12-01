from __future__ import annotations

import random
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from leyla.tools.custom_string import welcome_function
from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Welcome(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        welcome = self.bot.config.db.guilds.welcome
        if await welcome.count_documents({"_id": member.guild.id}) == 0:
            return

        data = await welcome.find_one({"_id": member.guild.id})
        if data is None:
            return

        channel_id = data.get("welcome_channel")
        channel = member.guild.get_channel(channel_id) if isinstance(channel_id, int) else None
        template = data.get("welcome_message")

        if isinstance(channel, discord.abc.Messageable) and isinstance(template, str) and template:
            message = welcome_function(member, template)

            variants = data.get("welcome_messages")
            if isinstance(variants, list) and variants:
                variant = random.choice(variants)
                if isinstance(variant, str):
                    message = welcome_function(member, variant)

            await channel.send(view=ui_message(message))

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        welcome = self.bot.config.db.guilds.welcome
        if await welcome.count_documents({"_id": member.guild.id}) == 0:
            return

        data = await welcome.find_one({"_id": member.guild.id})
        if data is None:
            return

        channel_id = data.get("goodbye_channel")
        channel = member.guild.get_channel(channel_id) if isinstance(channel_id, int) else None
        template = data.get("goodbye_message")

        if isinstance(channel, discord.abc.Messageable) and isinstance(template, str) and template:
            message = welcome_function(member, template)

            variants = data.get("goodbye_messages")
            if isinstance(variants, list) and variants:
                variant = random.choice(variants)
                if isinstance(variant, str):
                    message = welcome_function(member, variant)

            await channel.send(view=ui_message(message))


async def setup(bot: Leyla) -> None:
    await bot.add_cog(Welcome(bot))
