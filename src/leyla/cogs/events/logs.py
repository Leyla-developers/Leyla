from __future__ import annotations

from typing import TYPE_CHECKING, cast

import discord
from discord.ext import commands

from leyla.tools.update_changer import updated_username

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Logs(commands.Cog):

    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    async def get_channel(self, guild: discord.Guild) -> discord.abc.Messageable | None:
        """Канал логов гильдии; пустые записи вычищаются."""
        if await self.bot.config.db.guilds.logs.count_documents({"guild": guild.id}) == 0:
            return None

        data = await self.bot.config.db.guilds.logs.find_one({"guild": guild.id})
        if data is None:
            await self.bot.config.db.guilds.logs.delete_one({"guild": guild.id})
            return None

        channel_id = data.get("channel")
        channel = self.bot.get_channel(channel_id) if isinstance(channel_id, int) else None
        return channel if isinstance(channel, discord.abc.Messageable) else None

    def icon_url(self, guild: discord.Guild) -> str | None:
        """Иконка гильдии, в её отсутствие — аватар бота (для футеров логов)."""
        if guild.icon is not None:
            return guild.icon.url
        avatar = self.bot.user.avatar if self.bot.user is not None else None
        return avatar.url if avatar is not None else None

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member) -> None:
        channel = await self.get_channel(member.guild)
        if channel is None: return
        await channel.send(view=await self.bot.embeds.simple(
            title="Новый участник тут зашёл :3",
            fields=[{"name": "Никнейм пользователя", "value": updated_username(member), "inline": True}],
            footer={"text": f"Дата регистрации: {member.created_at.strftime('%Y.%m.%d %H:%M:%S')}", "icon_url": self.icon_url(member.guild)},
            thumbnail=member.display_avatar.url,
            color=discord.Colour.red()
        ))

    @commands.Cog.listener()
    async def on_member_remove(self, member: discord.Member) -> None:
        channel = await self.get_channel(member.guild)
        if channel is None: return
        await channel.send(view=await self.bot.embeds.simple(
            title="Кто-то ушёл отседова...(",
            fields=[{"name": "Никнейм пользователя", "value": updated_username(member), "inline": True}],
            footer={"text": f"Дата регистрации: {member.created_at.strftime('%Y.%m.%d %H:%M:%S')}", "icon_url": self.icon_url(member.guild)},
            thumbnail=member.display_avatar.url,
            color=discord.Colour.red()
        ))

    @commands.Cog.listener()
    async def on_message_delete(self, message: discord.Message) -> None:
        if message.guild is None: return
        channel = await self.get_channel(message.guild)
        if channel is None or message.author.bot: return
        log_channel = cast("discord.abc.GuildChannel", message.channel)
        await channel.send(view=await self.bot.embeds.simple(
            title="Удалённое сообщение.",
            description=message.content,
            footer={"text": f"Канал: {log_channel.name}", "icon_url": self.icon_url(message.guild)},
            fields=[{"name": "Автор сообщения", "value": f"{message.author.mention} [{message.author.name}]"}],
            url=log_channel.jump_url,
            thumbnail=message.author.display_avatar.url,
            image=message.attachments[0].proxy_url if message.attachments else None,
            color=discord.Colour.red()
        ))

    @commands.Cog.listener()
    async def on_message_edit(self, before: discord.Message, after: discord.Message) -> None:
        if after.guild is None: return
        channel = await self.get_channel(after.guild)
        if channel is None or after.content == before.content or len(after.content) > 4096 or len(before.content) > 4096 or after.author.bot: return
        log_channel = cast("discord.abc.GuildChannel", after.channel)
        await channel.send(view=await self.bot.embeds.simple(
            title="Изменённое сообщение.",
            description=f'**До:** {before.content}\n**После:** {after.content}',
            footer={"text": f"Канал: {log_channel.name}", "icon_url": self.icon_url(after.guild)},
            fields=[{"name": "Автор сообщения", "value": f"{after.author.mention} [{after.author!s}]"}],
            url=after.jump_url,
            thumbnail=after.author.display_avatar.url,
            color=discord.Colour.dark_orange(),
            image=after.attachments[0].proxy_url if bool(after.attachments) else None
        ))

    @commands.Cog.listener()
    async def on_member_update(self, before: discord.Member, after: discord.Member) -> None:
        channel = await self.get_channel(after.guild)
        if channel is None:
            return

        description: str | None = None
        image: str | None = None

        if before.name != after.name:
            description = f"Никнейм `{before.name}` был сменён на `{after.name}`"
        elif before.display_name != after.display_name:
            description = f"Никнейм `{before.display_name}` был сменён на `{after.display_name}`"
        elif before.display_avatar.url != after.display_avatar.url:
            description = f"Аватар {after.name} был сменён."
            image = after.display_avatar.url
        elif before.banner != after.banner:
            old_banner = before.banner.url if before.banner is not None else self.icon_url(after.guild)
            description = f"Баннер {after.name} был сменён.\n[Прошлый баннер]({old_banner}) | [Новый баннер]({after.banner.url if after.banner else None})"
            image = after.banner.url if after.banner is not None else None

        await channel.send(view=await self.bot.embeds.simple(
            title='Изменение профиля участника',
            url=f"https://discord.com/users/{after.id}",
            description=description,
            image=image
        ))

    @commands.Cog.listener()
    async def on_member_ban(self, guild: discord.Guild, member: discord.Member | discord.User) -> None:
        channel = await self.get_channel(guild)
        if channel is None:
            return
        if await self.bot.config.db.guilds.logs.count_documents({"_id": guild.id}) != 0:
            return

        view = await self.bot.embeds.simple(
            title="Бан участника",
            fields=[
                {"name": "Забаненный", "value": updated_username(member)}
            ]
        )

        await channel.send(view=view)

    @commands.Cog.listener()
    async def on_member_unban(self, guild: discord.Guild, member: discord.Member | discord.User) -> None:
        channel = await self.get_channel(guild)
        if channel is None: return
        data = await self.bot.config.db.guilds.logs.find_one({"_id": guild.id})
        if not data or not data.get("moderation"): return

        view = await self.bot.embeds.simple(
            title="Разбан участника",
            fields=[
                {"name": "Разбаненный", "value": updated_username(member)}
            ]
        )

        await channel.send(view=view)

    @commands.Cog.listener()
    async def on_guild_channel_create(self, channel: discord.abc.GuildChannel) -> None:
        logs_channel = await self.get_channel(channel.guild)
        if logs_channel is None: return
        await logs_channel.send(view=await self.bot.embeds.simple(
            title="Новый канал :eyes:",
            url=channel.jump_url,
            description=f"Канал: **{channel.mention}**",
            footer={"text": f"Дата создания: {channel.created_at.strftime('%Y.%m.%d %H:%M:%S')}", "icon_url": self.icon_url(channel.guild)},
            thumbnail=self.icon_url(channel.guild),
            color=discord.Colour.red()
        ))

    @commands.Cog.listener()
    async def on_guild_channel_delete(self, channel: discord.abc.GuildChannel) -> None:
        logs_channel = await self.get_channel(channel.guild)
        if logs_channel is None: return
        await logs_channel.send(view=await self.bot.embeds.simple(
            title="Удаление канала :eyes:",
            url=channel.jump_url,
            description=f"Канал назывался: **{channel.name}**",
            thumbnail=self.icon_url(channel.guild),
            color=discord.Colour.red()
        ))

    @commands.Cog.listener()
    async def on_thread_join(self, thread: discord.Thread) -> None:
        logs_channel = await self.get_channel(thread.guild)
        if logs_channel is None: return
        created_at = thread.created_at
        await logs_channel.send(view=await self.bot.embeds.simple(
            title="Новая ветка :eyes:",
            url=thread.jump_url,
            description=f"Название ветки: **{thread.name}**",
            footer={"text": f"Дата создания: {created_at.strftime('%Y.%m.%d %H:%M:%S')}", "icon_url": self.icon_url(thread.guild)} if created_at is not None else None,
            thumbnail=self.icon_url(thread.guild),
            color=discord.Colour.red()
        ))

    @commands.Cog.listener()
    async def on_thread_remove(self, thread: discord.Thread) -> None:
        logs_channel = await self.get_channel(thread.guild)
        if logs_channel is None: return
        await logs_channel.send(view=await self.bot.embeds.simple(
            title="Удаление ветки :eyes:",
            description=f"Ветка называлась **{thread.name}**",
            thumbnail=self.icon_url(thread.guild),
            color=discord.Colour.red()
        ))


async def setup(bot: Leyla) -> None:
    await bot.add_cog(Logs(bot))
