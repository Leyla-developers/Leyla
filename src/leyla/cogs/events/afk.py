from __future__ import annotations

from datetime import datetime
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Afk(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if message.guild is None:
            return

        afk = self.bot.config.db.members.afk
        if await afk.count_documents({"guild": message.guild.id}) == 0:
            return

        if message.author.bot:
            return

        guild_afk_members = [i['member'] async for i in afk.find({"guild": message.guild.id})]

        if message.author.id in guild_afk_members:
            data = await afk.find_one({"guild": message.guild.id, "member": message.author.id})
            await afk.delete_one({"guild": message.guild.id, "member": message.author.id})
            time = data.get('time') if data is not None else None
            reason = data.get('reason') if data is not None else None

            if isinstance(time, datetime) and isinstance(reason, str):
                await message.channel.send(view=ui_message(
                    f"Смотрите, кто пришёл! {message.author.mention}, не устал(а) быть в AFK? | Вы пробыли в AFK <t:{round(time.timestamp())}:R> | Причина: {reason}"))
        else:
            members: list[str] = []

            for i in message.mentions:
                if i.id in guild_afk_members:
                    members.append(i.name)
                    await message.channel.send(view=ui_message(
                        f'Ну, вообще-то, эт{"а" if len(members) == 1 else "и"} {"милашка" if len(members) == 1 else "милашки"} в AFK. Не думаю, что {"его(её)" if len(members) == 1 else "их"} стоит тревожить. ({"".join(members)})'))
                    return


async def setup(bot: Leyla) -> None:
    await bot.add_cog(Afk(bot))
