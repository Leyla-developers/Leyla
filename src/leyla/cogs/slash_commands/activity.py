from typing import Any, Literal

import discord
from discord import app_commands
from discord.ext import commands

from leyla.tools.interactions import send

# ID встроенных приложений Discord (раньше брались из библиотеки DiscordActivity, которая завязана на disnake)
ACTIVITIES: dict[str, int] = {
    'youtube': 755600276941176913,
    'poker': 755827207812677713,
    'betrayal': 773336526917861400,
    'fishing': 814288819477020702,
    'chess': 832012774040141894,
    'letter-tile': 879863686565621790,
    'word-snack': 879863976006127627,
    'doodle-crew': 878067389634314250,
}


class Activities(commands.Cog, name='активности'):

    COG_EMOJI = "<:AVAVVAVA:919119257063792670>"

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    @app_commands.command(name="activity", description="Всякие разные голосовые активности для кАнальчика")
    async def discord_activity(
        self,
        inter: discord.Interaction[Any],
        voice_channel: discord.VoiceChannel,
        activity_name: Literal['youtube', 'poker', 'betrayal', 'word-snack', 'doodle-crew'],
    ) -> None:
        invite = await voice_channel.create_invite(
            max_age=604800,
            max_uses=100,
            target_type=discord.InviteTarget.embedded_application,
            target_application_id=ACTIVITIES[activity_name],
        )
        await send(inter, f'[Кликни сюда, чтобы начать!](https://discord.gg/{invite.code})')


async def setup(bot: Any) -> None:
    await bot.add_cog(Activities(bot))
