from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import TYPE_CHECKING, Any, cast

import discord
from discord import app_commands

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

GROUP_OPTION_TYPES = {
    discord.AppCommandOptionType.subcommand.value,
    discord.AppCommandOptionType.subcommand_group.value,
}

TEXT_OPTION_TYPES = {
    discord.AppCommandOptionType.string.value,
    discord.AppCommandOptionType.integer.value,
    discord.AppCommandOptionType.number.value,
    discord.AppCommandOptionType.boolean.value,
}


def option_words(options: Iterable[Mapping[str, Any]]) -> list[str]:
    words: list[str] = []
    for option in options:
        if option.get("type") in GROUP_OPTION_TYPES:
            words.append(str(option.get("name")))
            words.extend(option_words(cast("Iterable[Mapping[str, Any]]", option.get("options", []))))
        elif option.get("type") in TEXT_OPTION_TYPES:
            words.append(f"{option.get('name')}: {option.get('value')}")
    return words


def command_request(interaction: discord.Interaction[Any]) -> tuple[str, str]:
    data = cast("Mapping[str, Any]", interaction.data or {})
    name = str(data.get("name", "unknown"))
    words = option_words(cast("Iterable[Mapping[str, Any]]", data.get("options", [])))
    return name, " ".join([f"/{name}", *words])


class LeylaTree(app_commands.CommandTree["Leyla"]):
    async def interaction_check(self, interaction: discord.Interaction[Leyla], /) -> bool:
        if interaction.type is not discord.InteractionType.application_command:
            return True

        name, request = command_request(interaction)
        await self.client.ads.prepare_command(
            chat_id=interaction.channel_id or interaction.user.id,
            user_id=interaction.user.id,
            request=request,
            tool=name,
        )
        return True
