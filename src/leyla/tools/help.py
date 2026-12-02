from typing import Any

import discord
from discord import SelectOption, app_commands

from leyla.tools.interactions import send
from leyla.tools.ui import message


def visible_cogs(bot: Any) -> list[Any]:
    """Коги, которые показываются в справке: не скрытые и со слэш-командами."""
    cogs = [bot.get_cog(cog) for cog in bot.cogs]
    return [
        cog
        for cog in cogs
        if not hasattr(cog, "hidden")
        and len(cog.get_app_commands()) > 0
        and cog.qualified_name
    ]


def generate_options(cogs: list[Any]) -> list[SelectOption]:
    return [
        SelectOption(
            label=cog.qualified_name.capitalize(),
            description=cog.description,
            emoji=getattr(cog, "COG_EMOJI", None),
        )
        for cog in cogs
    ][:25]

def command_usage(command: app_commands.Command[Any, Any, Any]) -> str:
    params = " ".join(
        f"<{p.display_name}>" if p.required else f"[{p.display_name}]"
        for p in command.parameters
    )
    return f"/{command.qualified_name} {params}".strip()


class DropDown(discord.ui.Select[Any]):
    def __init__(self, author: discord.abc.User, options: list[SelectOption], bot: Any) -> None:
        # self.options — свойство discord.ui.Select, поэтому храним опции под другим именем
        self.help_options = options
        self.bot = bot
        self.author = author
        super().__init__(
            placeholder="Выберите категорию",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="help_dropdown",
        )

    async def callback(self, interaction: discord.Interaction[Any]) -> None:
        cog = self.bot.get_cog(self.values[0].lower())
        commands = [f"**/{i.name}** - {i.description}" for i in cog.get_app_commands()]

        await send(
            interaction,
            view=message(
                title=f"{cog.COG_EMOJI} | {cog.qualified_name.capitalize()}",
                description=cog.description,
                fields=[{"name": "Команды этого модуля", "value": "\n".join(commands)}],
                view=Views(interaction.user, self.help_options, self.bot),
            ),
            ephemeral=True,
        )


class Views(discord.ui.View):
    def __init__(self, author: discord.abc.User, options: list[SelectOption], bot: Any) -> None:
        super().__init__()
        self.add_item(DropDown(author, options, bot))
