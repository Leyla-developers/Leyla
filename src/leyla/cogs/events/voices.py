from __future__ import annotations

from contextlib import suppress
from typing import TYPE_CHECKING

import discord
from discord.ext import commands

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Voices(commands.Cog):

    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @commands.Cog.listener()
    async def on_voice_state_update(self, member: discord.Member, before: discord.VoiceState, after: discord.VoiceState) -> None:
        voice = self.bot.config.db.guilds.voice
        if await voice.count_documents({"_id": member.guild.id}) == 0:
            return

        data = await voice.find_one({"_id": member.guild.id})
        if data is None:
            return

        permissions: dict[discord.Member | discord.Role | discord.Object, discord.PermissionOverwrite] = {
            member: discord.PermissionOverwrite(
                connect=True,
                mute_members=True,
                move_members=True,
                manage_channels=True
            )
        }

        lobby_id = data.get("lobby")
        channel_id = data.get("channel")
        category = self.bot.get_channel(lobby_id) if isinstance(lobby_id, int) else None
        channel = self.bot.get_channel(channel_id) if isinstance(channel_id, int) else None
        voice_channel: discord.VoiceChannel | None = None

        if isinstance(category, discord.CategoryChannel):
            if isinstance(channel, discord.VoiceChannel) and member in channel.members:
                voice_channel = await category.create_voice_channel(name=f"Комната {member.name}", overwrites=permissions)
        else:
            with suppress(Exception):
                if isinstance(channel, discord.VoiceChannel):
                    parent = channel.category
                    if parent is not None:
                        voice_channel = await parent.create_voice_channel(name=f"Комната {member.name}", overwrites=permissions)
                    else:
                        voice_channel = await member.guild.create_voice_channel(name=f"Комната {member.name}", overwrites=permissions)

        if voice_channel is None:
            return

        room = voice_channel
        with suppress(Exception):
            await member.move_to(room)
            await self.bot.wait_for('voice_state_update', check=lambda x, y, z: len(room.members) == 0)
            await room.delete()


async def setup(bot: Leyla) -> None:
    await bot.add_cog(Voices(bot))
