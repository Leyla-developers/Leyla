from __future__ import annotations

from collections.abc import Callable, Iterable
from types import CoroutineType
from typing import TYPE_CHECKING, Any

import discord
from discord import app_commands
from discord.ext import commands

from leyla.tools.buttons import SupportButton
from leyla.tools.exceptions import CustomError, NSFWChannelRequired
from leyla.tools.interactions import send
from leyla.tools.ui import message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

DESCRIPTIONS: dict[type[BaseException] | int, str] = {
    commands.MissingPermissions: r"У тебя недостаточно прав, милый \🥺",
    app_commands.MissingPermissions: r"У тебя недостаточно прав, милый \🥺",
    commands.BotMissingPermissions: "У меня нет прав на это(",
    app_commands.BotMissingPermissions: "У меня нет прав на это(",
    commands.UserNotFound: "Этот человечек не найден, проверь ID/Тег/Никнейм на правильность :eyes:",
    commands.MemberNotFound: "Этот человечек не найден на этом сервере, проверь ID/Тег/Никнейм на правильность :eyes:",
    CustomError: "Произошла какая-то ошибка, можешь прочитать ошибку ниже, Милое моё существо.",
    commands.NSFWChannelRequired: "В этом чате нельзя поразвлекаться(",
    NSFWChannelRequired: "В этом чате нельзя поразвлекаться(",
    commands.MissingRequiredArgument: r"Вы пропустили какой-то аргумент \🤔",
    commands.NotOwner: "Вы не мой папочка, чтобы мне указывать uwu.",
    commands.RoleNotFound: "Я не нашла такой роли, попробуйте ещё раз!",
    commands.GuildNotFound: "Я не нашла такого сервера!\nПроверьте правильность написания названия/ID. [Ну или вы можете добавить меня туда!)](https://discord.com/oauth2/authorize?client_id=828934385112711188&scope=bot+applications.commands)",
    50013: "У меня нет прав на это("
}

UNKNOWN_ERROR = "Произошла неизвестная ошибка, пожалуйста, отправьте ошибку на [сервер технической поддержки](https://discord.gg/43zapTjgvm)"

PERMISSIONS: dict[str, str] = {
    "administrator": "Администратор",
    "ban_members": "Банить участников",
    "kick_members": "Выгонять участников",
    "manage_guild": "Управлять сервером",
    "send_messages": "Отправлять сообщения",
    "view_channel": "Просматривать канал",
    "manage_roles": "Управлять ролями"
}


def nsfw_channels_field(text_channels: Iterable[discord.TextChannel]) -> tuple[str, str]:
    channels = [channel.mention for channel in text_channels if channel.nsfw]
    return (
        "Поэтому воспользуйтесь одним из NSFW-каналов",
        "\n".join(channels) if channels else "На сервере нет NSFW каналов :("
    )


class OnErrors(commands.Cog):
    def __init__(self, bot: Leyla) -> None:
        self.bot = bot
        self.emoji = "<:leyla_middle_finger:975200963612803174>"
        self._old_tree_error: Callable[[discord.Interaction[Any], app_commands.AppCommandError], CoroutineType[Any, Any, None]] | None = None

    async def cog_load(self) -> None:
        # В discord.py ошибки слэш-команд приходят не в событие, а в CommandTree.on_error
        self._old_tree_error = self.bot.tree.on_error
        self.bot.tree.on_error = self.on_app_command_error

    async def cog_unload(self) -> None:
        if self._old_tree_error is not None:
            self.bot.tree.on_error = self._old_tree_error

    @commands.Cog.listener()
    async def on_command_error(self, ctx: commands.Context[Any], cmd_error: commands.CommandError) -> None:
        fields: list[Any] = []

        if isinstance(cmd_error, (commands.MissingPermissions, commands.BotMissingPermissions)):
            fields.append(("Недостающие права", ", ".join(PERMISSIONS.get(i, i) for i in cmd_error.missing_permissions)))

        if isinstance(cmd_error, CustomError):
            fields.append(("Описание ошибки", str(cmd_error)))

        if isinstance(cmd_error, commands.MissingRequiredArgument) and ctx.command is not None:
            fields.append(("Использование", f"`{ctx.prefix}{ctx.command.usage}`"))

        if type(cmd_error) not in DESCRIPTIONS:
            if isinstance(cmd_error, commands.CommandNotFound):
                return

            fields.append(("Описание ошибки", str(cmd_error)))

        if isinstance(cmd_error, commands.NSFWChannelRequired) and ctx.guild is not None:
            fields.append(nsfw_channels_field(ctx.guild.text_channels))

        await ctx.reply(view=message(
            title=f"{self.emoji} Произошла ошибка",
            description=DESCRIPTIONS.get(type(cmd_error), UNKNOWN_ERROR),
            fields=fields,
            color=discord.Colour.red(),
        ))

    async def on_app_command_error(self, inter: discord.Interaction[Any], cmd_error: app_commands.AppCommandError) -> None:
        # Исключения из тела команды discord.py оборачивает в CommandInvokeError
        error: BaseException = cmd_error
        if isinstance(cmd_error, app_commands.CommandInvokeError):
            error = cmd_error.original

        fields: list[Any] = []

        if isinstance(error, (app_commands.MissingPermissions, app_commands.BotMissingPermissions, commands.MissingPermissions, commands.BotMissingPermissions)):
            fields.append(("Недостающие права", ", ".join(PERMISSIONS.get(i, i) for i in error.missing_permissions)))

        if isinstance(error, CustomError):
            fields.append(("Описание ошибки", str(error)))

        if isinstance(error, NSFWChannelRequired) and inter.guild is not None:
            fields.append(nsfw_channels_field(inter.guild.text_channels))

        key = 50013 if '50013' in str(error) else type(error)
        description = DESCRIPTIONS.get(key, f"{UNKNOWN_ERROR}\n```py\n{error}```")

        await send(inter, view=message(
            title=f"{self.emoji} Произошла ошибка",
            description=description,
            fields=fields,
            color=discord.Colour.red(),
            view=SupportButton(),
        ), ephemeral=True)


async def setup(bot: Leyla) -> None:
    await bot.add_cog(OnErrors(bot))
