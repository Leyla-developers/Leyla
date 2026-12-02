from __future__ import annotations

from typing import TYPE_CHECKING, Any

import discord
import emoji as emj
from discord.ext import commands

from leyla.services.database import Document

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class EmojiRole(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    async def get_data_from_db(self, message_id: int) -> Document | None:
        emojirole = self.bot.config.db.guilds.emojirole
        if await emojirole.count_documents({"_id": message_id}) == 0:
            return None
        return await emojirole.find_one({"_id": message_id})

    @commands.Cog.listener()
    async def on_raw_reaction_add(self, payload: discord.RawReactionActionEvent) -> None:
        if payload.guild_id is None:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return

        member = await guild.fetch_member(payload.user_id)

        if member.bot:
            return

        data = await self.get_data_from_db(payload.message_id)
        if data is None:
            return

        # emoji 2.x удалил UNICODE_EMOJI_ALIAS_ENGLISH — обращение сохранено как было
        aliases: Any = emj.UNICODE_EMOJI_ALIAS_ENGLISH  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType, reportUnknownVariableType]
        emoji_data = payload.emoji if payload.emoji in aliases else str(payload.emoji)

        if data['_id'] == payload.message_id:
            emojis = data.get("emojis")
            if not isinstance(emojis, list):
                return
            for i in emojis:
                if not isinstance(i, dict):
                    continue
                if isinstance(emoji_data, str) and emoji_data in i:
                    targets = i[emoji_data]
                    if not isinstance(targets, list):
                        continue
                    for j in targets:
                        if isinstance(j, (int, str)):
                            role = guild.get_role(int(j))
                            if role is not None:
                                await member.add_roles(role)

    @commands.Cog.listener()
    async def on_raw_reaction_remove(self, payload: discord.RawReactionActionEvent) -> None:
        if payload.guild_id is None:
            return

        guild = self.bot.get_guild(payload.guild_id)
        if guild is None:
            return

        member = await guild.fetch_member(payload.user_id)

        data = await self.get_data_from_db(payload.message_id)
        if data is None:
            return

        # emoji 2.x удалил UNICODE_EMOJI_ALIAS_ENGLISH — обращение сохранено как было
        aliases: Any = emj.UNICODE_EMOJI_ALIAS_ENGLISH  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType, reportUnknownVariableType]
        emoji_data = payload.emoji if payload.emoji in aliases else str(payload.emoji)

        if data['_id'] == payload.message_id:
            emojis = data.get("emojis")
            if not isinstance(emojis, list):
                return
            for i in emojis:
                if not isinstance(i, dict):
                    continue
                if isinstance(emoji_data, str) and emoji_data in i:
                    targets = i[emoji_data]
                    if not isinstance(targets, list):
                        continue
                    for j in targets:
                        if isinstance(j, (int, str)):
                            role = guild.get_role(int(j))
                            if role is not None:
                                await member.remove_roles(role)


async def setup(bot: Leyla) -> None:
    await bot.add_cog(EmojiRole(bot))
