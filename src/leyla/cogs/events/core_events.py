from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class CoreEvents(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message) -> None:
        alt_ctx = await self.bot.get_context(after)

        if after.content.lower() == before.content.lower() or not alt_ctx.command or after.author.bot:
            return

        emoji = '↩️'
        await after.add_reaction(emoji)

        def check(payload: discord.RawReactionActionEvent) -> bool:
            return payload.user_id == after.author.id and payload.message_id == after.id

        try:
            await self.bot.wait_for('raw_reaction_add', check=check, timeout=5)
            await self.bot.process_commands(after)
            await after.clear_reactions()
        except asyncio.TimeoutError:
            await after.clear_reactions()

    @commands.Cog.listener()
    async def on_connect(self) -> None:
        # Музыка раньше подгружалась здесь, потому что ей нужен bot.user.
        # В discord.py коги грузятся в setup_hook, когда bot.user уже известен.
        print('Я подключилась к этой хуйне.')

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        if self.bot.user is not None and message.content == self.bot.user.mention:
            await message.reply(view=ui_message('Да, да, что такое?\nКоманды ты можешь посмотреть, введя `/` и найди мою аватарку в списке ботов. Там будут все команды, которые я могу тебе дать\n\n— Ссылка на сервер: <https://discord.gg/43zapTjgvm>\n— Сайт бота: <https://leylabot.ml/>\n— Пригласи меня и на другие сервера, тыкнув на кнопочку в профиле \\🥺'))

    @commands.Cog.listener()
    async def on_guild_join(self, guild: discord.Guild) -> None:
        channel = self.bot.get_channel(864408447029215232)
        if not isinstance(channel, discord.abc.Messageable):
            return

        owner = guild.owner
        await channel.send(
            view=await self.bot.embeds.simple(
                title=f'Меня добавили на {guild.name}',
                description=f"Теперь у меня **{len(self.bot.guilds)}** серверов",
                fields=[
                    {"name": "Участников", "value": len(guild.members)},
                    {"name": "Ботов", "value": len([i.id for i in guild.members if i.bot])}
                ],
                image=guild.icon.url if guild.icon else owner.display_avatar.url if owner is not None else None,
                color=discord.Color.green()
            )
        )

    @commands.Cog.listener()
    async def on_guild_remove(self, guild: discord.Guild) -> None:
        channel = self.bot.get_channel(864408447029215232)
        if not isinstance(channel, discord.abc.Messageable):
            return

        await channel.send(
            view=await self.bot.embeds.simple(
                title=f'Меня убрали с {guild.name}',
                description=f"Теперь у меня **{len(self.bot.guilds)}** серверов",
                fields=[
                    {"name": "Участников", "value": len(guild.members), "inline": True},
                    {"name": "Ботов", "value": len([i.id for i in guild.members if i.bot]), "inline": True}
                ],
                color=discord.Color.red()
            )
        )


async def setup(bot: Leyla) -> None:
    await bot.add_cog(CoreEvents(bot))
