from __future__ import annotations

import random
import re
from datetime import timedelta
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class AntiInvite(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot
        self.regexp = r'(https:\/\/)?(www\.)?(((discord(app)?)?\.com\/invite)|((discord(app)?)?\.gg))\/(.+)'
        self.compiled_regex = re.compile(self.regexp)


    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        # findall возвращает list[Any], поэтому сужаем через аннотацию: группы — всегда str
        message_data: list[tuple[str, ...]] = self.compiled_regex.findall(message.content)

        if len(message_data) == 0:
            return

        if message.guild is None:
            return

        invites = self.bot.config.db.guilds.invites
        if await invites.count_documents({"_id": message.guild.id}) == 0:
            return

        data = await invites.find_one({"_id": message.guild.id})
        if data is None:
            return

        if data.get('admin_ignore'):
            return

        if message.author.bot:
            return

        invite = await self.bot.fetch_invite(message_data[0][-1])
        if invite.guild is None or invite.guild.id == message.guild.id:
            return

        if data.get('mode'):
            warning = data.get('message')
            if isinstance(warning, str) and warning:
                await message.channel.send(view=ui_message(warning), delete_after=2)

            member = message.author
            if not isinstance(member, discord.Member):
                return

            # settings пишет action либо строкой ('ban'/'kick'/'warn'),
            # либо для тайм-аута — {"timeout": {"duration": секунды}}
            match data.get('action'):
                case 'ban':
                    await member.ban(reason="Отправление приглашения [AUTOMOD]")
                case {'timeout': {'duration': duration}} if isinstance(duration, int):
                    await member.timeout(timedelta(seconds=duration))
                case 'kick':
                    await member.kick(reason="Отправление приглашения [AUTOMOD]")
                case 'warn':
                    await self.bot.config.db.moderation.warns.insert_one({"guild": message.guild.id, "member": member.id, "reason": "Не отправляй приглашения! | (Автомодерация)", "warn_id": random.randint(10000, 99999)})
                case _:
                    pass

            await message.delete()


async def setup(bot: Leyla) -> None:
    await bot.add_cog(AntiInvite(bot))
