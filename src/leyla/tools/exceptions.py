from collections.abc import Callable
from typing import Any

import discord
from discord import app_commands
from discord.ext import commands


class CustomError(commands.CommandError):
    def __init__(self, *args: Any) -> None:
        self.args = args
        super().__init__(*args)


class NSFWChannelRequired(app_commands.CheckFailure):
    """Слэш-команду вызвали не в NSFW канале."""

    def __init__(self, channel: discord.abc.Snowflake | None) -> None:
        self.channel = channel
        super().__init__(
            f"Channel '{channel}' needs to be NSFW for this command to work."
        )


def is_nsfw() -> Callable[[Any], Any]:
    """Аналог `commands.is_nsfw()` для слэш-команд."""

    async def predicate(interaction: discord.Interaction[Any]) -> bool:
        channel = interaction.channel

        if (
            isinstance(
                channel, (discord.TextChannel, discord.VoiceChannel, discord.Thread)
            )
            and channel.is_nsfw()
        ):
            return True

        raise NSFWChannelRequired(channel)

    return app_commands.check(predicate)
