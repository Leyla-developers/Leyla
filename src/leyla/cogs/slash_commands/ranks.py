from abc import ABC, abstractmethod
from asyncio import sleep
from contextlib import suppress
from io import BytesIO
from typing import TYPE_CHECKING, Any, NewType

import discord
from discord import app_commands
from discord.ext import commands

from leyla.services.database import JSON
from leyla.tools.custom_string import level_string
from leyla.tools.exceptions import CustomError
from leyla.tools.images import user_rank_card
from leyla.tools.interactions import send
from leyla.tools.paginator import Paginator
from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

Level = NewType('Level', int)
LeylaMemberID = NewType('LeylaMemberID', int)
LeylaRoleID = NewType('LeylaRoleID', int)
LeylaGuildID = NewType('LeylaGuildID', int)


def _mongo_int(value: JSON, default: int = 0) -> int:
    """Числовое значение поля документа: int, float или str-ключ Mongo."""
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        return int(value)
    return default


class RanksRepository(ABC):
    @abstractmethod
    async def get_role_by_member_data(self, guild_id: LeylaGuildID, member_id: LeylaMemberID, lvl: Level, role_id: LeylaRoleID) -> None: ...


class Ranks(RanksRepository):
    def __init__(self, bot: "Leyla") -> None:
        self.bot = bot

    async def get_role_by_member_data(self, guild_id: LeylaGuildID, member_id: LeylaMemberID, lvl: Level, role_id: LeylaRoleID) -> None:
        data = await self.bot.config.db.members.levels.find_one({"guild": guild_id, 'member': member_id})
        member_lvl = data.get('lvl') if data is not None else None

        if isinstance(member_lvl, int) and member_lvl >= lvl:
            guild_object = self.bot.get_guild(guild_id)

            if guild_object is None:
                return

            member_object = guild_object.get_member(member_id)
            role_object = guild_object.get_role(role_id)

            if member_object is None or role_object is None:
                return

            await member_object.add_roles(role_object)


class RanksCog(commands.Cog, name="уровни", description="Ну, уровни, да"):

    COG_EMOJI = "<:flying_hearts:875710807206416455>"

    def __init__(self, bot: "Leyla") -> None:
        self.bot = bot

    async def levels_enabled(self, inter: discord.Interaction[Any]) -> bool:
        guild = inter.guild

        if guild is None:
            return False

        data = await self.bot.config.db.members.levels.find_one({"_id": guild.id})
        mode = data.get('mode') if data is not None else None
        return bool(mode)

    async def add_level_role(self, guild: LeylaGuildID, member: LeylaMemberID, lvl: Level) -> None:
        ranks_class = Ranks(self.bot)
        data = await self.bot.config.db.members.levels.find_one({"_id": guild})

        if data is None:
            return

        raw_roles = data.get('roles')

        if not isinstance(raw_roles, list):
            return

        roles: list[int] = [] # Не делайте так, вы матерям ещё нужны
        for role_entry in raw_roles:
            if not isinstance(role_entry, dict):
                continue
            for role_id, level in role_entry.items():
                if _mongo_int(level) <= lvl:
                    roles.append(_mongo_int(role_id))

        for role_id in roles:
            await ranks_class.get_role_by_member_data(guild, member, lvl, LeylaRoleID(role_id))

    async def formula(self, member: discord.Member) -> bool:
        data = await self.bot.config.db.members.levels.find_one({"guild": member.guild.id, "member": member.id})

        if data is None:
            return False

        lvl = _mongo_int(data.get('lvl'))
        xp = _mongo_int(data.get('xp'))
        need_xp = 5*(lvl**2)+50*lvl+100

        return xp >= need_xp

    async def get_level_up_message(self, message: discord.Message) -> None:
        guild = message.guild

        if guild is None:
            return

        settings = await self.bot.config.db.members.levels.find_one({"_id": guild.id})

        if settings is None or not settings.get('message'):
            return

        channel_id = settings.get('channel')
        channel = guild.get_channel(channel_id) if isinstance(channel_id, int) else None

        if channel_id and channel is None:
            return

        target = channel if isinstance(channel, discord.abc.Messageable) else message.channel

        if not isinstance(message.author, discord.Member):
            return

        data = await level_string(self.bot, message.author)
        await target.send(view=ui_message(data))

    def get_guild_member_for_leaderboard(self, guild_id: int, member_id: int | None = None) -> str:
        cached_guild = self.bot.get_guild(guild_id)

        if cached_guild is None:
            return "Неизвестен"

        cached_member = cached_guild.get_member(member_id) if member_id is not None else None

        if cached_member is not None:
            return cached_member.mention

        return "Неизвестен"

    async def get_leaderboard_data(self, guild_id: int, limit: int) -> list[dict[str, JSON]]:
        data = [document async for document in self.bot.config.db.members.levels.find({"guild": guild_id})]
        data.sort(key=lambda document: (_mongo_int(document.get('lvl')), _mongo_int(document.get('xp'))), reverse=True)
        return data[:limit]

    def format_leaderboard_data(self, interaction: discord.Interaction[Any], data: list[dict[str, JSON]]) -> list[str]:
        level_data: list[str] = []
        guild_id = interaction.guild_id

        if guild_id is None:
            return []

        for position, member_data in enumerate(data):
            raw_member = member_data.get('member')
            member = self.get_guild_member_for_leaderboard(guild_id=guild_id, member_id=raw_member if isinstance(raw_member, int) else None)
            level = member_data.get('lvl')
            experience = member_data.get('xp')
            entry_string = f"{position + 1} | {member} - {level} | {experience}"
            level_data.append(entry_string)

        return level_data

    async def create_leaderboard_pages(self, data: list[str]) -> list[discord.ui.LayoutView]:
        pages: list[discord.ui.LayoutView] = []
        page_count = len(data) // 10
        for page_i in range(page_count):
            index = (page_i + 1) * 10
            page = await self.bot.embeds.simple(title="Лидеры по уровню", description="\n".join(data[index - 10:index]))
            pages.append(page)

        return pages

    @commands.Cog.listener()
    async def on_message(self, message: discord.Message) -> None:
        guild = message.guild

        if guild is None:
            return

        levels = self.bot.config.db.members.levels
        ignore_data = await levels.find_one({"_id": guild.id})

        if await levels.count_documents({"_id": guild.id}) == 0:
            await levels.insert_one({"_id": guild.id, "mode": False, "channel": None, "roles": None, "message": None, "users": [], "category": [], "channels": []})

        if await levels.count_documents({"guild": guild.id, "member": message.author.id}) == 0:
            await levels.insert_one({"guild": guild.id, "member": message.author.id, "xp": 0, "lvl": 1})

        if message.author.bot:
            return

        if ignore_data is None:
            return

        channels = ignore_data.get('channels')
        with suppress(Exception):
            if isinstance(channels, list) and message.channel.id in channels:
                return

        categories = ignore_data.get('category')
        with suppress(Exception):
            if isinstance(categories, list) and categories and isinstance(categories[0], int):
                category = self.bot.get_channel(categories[0])

                if isinstance(category, discord.CategoryChannel) and message.channel.id in [channel.id for channel in category.channels]:
                    return

        users = ignore_data.get('users')

        if isinstance(users, list) and message.author.id in users:
            return

        data = await levels.find_one({"guild": guild.id, "member": message.author.id})

        if data is None:
            return

        settings = await levels.find_one({"_id": guild.id})

        if settings is not None and settings.get('mode'):
            if not isinstance(message.author, discord.Member):
                return

            if await self.formula(message.author):
                new_lvl = _mongo_int(data.get('lvl')) + 1
                await levels.update_one({"guild": guild.id, "member": message.author.id}, {"$set": {"xp": 0, "lvl": new_lvl}})
                await self.get_level_up_message(message)
                kostil_ebani = await levels.find_one({"guild": guild.id, "member": message.author.id})

                if kostil_ebani is not None:
                    await self.add_level_role(LeylaGuildID(guild.id), LeylaMemberID(message.author.id), Level(_mongo_int(kostil_ebani.get('lvl'), 1)))
            else:
                await sleep(60)
                kostil_ebani = await levels.find_one({"guild": guild.id, "member": message.author.id})

                if kostil_ebani is not None:
                    xp = _mongo_int(kostil_ebani.get('xp'))
                    await levels.update_one({"guild": guild.id, "member": message.author.id}, {"$set": {"xp": xp + __import__('random').randint(15, 25)}})

    @app_commands.command(description="Узнать свой (или пользователя) опыт/уровень")
    async def rank(self, inter: discord.Interaction[Any], member: discord.Member | None = None) -> None:
        guild = inter.guild

        if guild is None:
            return

        target = member or inter.user

        if target.bot:
            raise CustomError("Боты не имеют этой привелегии :(")

        data = await self.bot.config.db.members.levels.find_one({"guild": guild.id, "member": target.id})

        if data is None:
            raise CustomError("Этот человечек ещё не общался тут(")
        elif not await self.levels_enabled(inter):
            raise CustomError("Система уровней не включена здесь!")

        lvl = _mongo_int(data.get('lvl'))
        xp = _mongo_int(data.get('xp'))
        need_xp = 5*(lvl**2)+50*lvl+100
        card: Any = user_rank_card(target, lvl, xp, need_xp, (xp / need_xp) * 100)
        card.save('user_card.png')

        with open('user_card.png', 'rb') as card_file:
            card_bytes = card_file.read()

        await send(inter, file=discord.File(BytesIO(card_bytes), 'user_card.png'), ephemeral=True)

    @app_commands.command(description="Список лидеров по уровню.")
    async def leaderboard(self, inter: discord.Interaction[Any]) -> None:
        guild = inter.guild

        if guild is None:
            return

        if not await self.levels_enabled(inter):
            raise CustomError("Система уровней не включена здесь!")

        iterable_data = await self.get_leaderboard_data(guild_id=guild.id, limit=100)
        level_data = self.format_leaderboard_data(interaction=inter, data=iterable_data)
        pages = await self.create_leaderboard_pages(data=level_data)

        await send(inter, view=Paginator(pages, inter.user).build())


async def setup(bot: "Leyla") -> None:
    await bot.add_cog(RanksCog(bot))
