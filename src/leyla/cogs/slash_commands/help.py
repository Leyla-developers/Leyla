from typing import Any

import discord
from discord import app_commands
from discord.ext import commands

from leyla.tools.exceptions import CustomError
from leyla.tools.help import Views, command_usage, generate_options, visible_cogs
from leyla.tools.interactions import send
from leyla.tools.ui import message


class Help(commands.Cog, name='помощь'):

    hidden = True

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    def all_commands(self, guild: discord.abc.Snowflake | None) -> list[app_commands.Command[Any, Any, Any]]:
        """Все слэш-команды (без групп), доступные на этом сервере."""
        top_level: list[app_commands.Command[Any, Any, Any] | app_commands.Group] = list(self.bot.tree.get_commands())

        if guild is not None:
            top_level += self.bot.tree.get_commands(guild=guild)

        result: list[app_commands.Command[Any, Any, Any]] = []
        for command in top_level:
            if isinstance(command, app_commands.Group):
                result.extend(c for c in command.walk_commands() if isinstance(c, app_commands.Command))
            else:
                result.append(command)

        return result

    @app_commands.command(name='help', description='Книжка заклинаний — список моих команд')
    @app_commands.describe(command='Команда, по которой нужна справка')
    async def help(self, inter: discord.Interaction[Any], command: str | None = None) -> None:
        cogs = visible_cogs(self.bot)
        view = Views(inter.user, generate_options(cogs), self.bot)

        if command is not None:
            name = command.strip().lstrip('/').lower()
            found = discord.utils.get(self.all_commands(inter.guild), qualified_name=name)

            if found is None:
                raise CustomError(f"Я не нашла такой команды, как **{command}**! Проверьте правильность написания команды.")

            fields = [('Правильное использование', f'`{command_usage(found)}`')]

            params = [f'**{p.display_name}** — {p.description}' for p in found.parameters if p.description and p.description != '…']
            if params:
                fields.append(('Параметры', '\n'.join(params)))

            await send(inter, view=message(
                title=f'Справка по заклинанию /{found.qualified_name}',
                description=found.description,
                fields=fields,
                view=view,
            ))
            return

        categories = ' '.join(
            f'`{cog.qualified_name.upper() if cog.qualified_name == "nsfw" else cog.qualified_name.capitalize()}`'
            for cog in cogs
        )
        description = (
            "Выберите категорию в меню ниже или напишите `/help команда`, "
            f"чтобы узнать подробнее о конкретной команде.\n {categories}"
        )
        await send(inter, view=message(
            title=f'Книжка заклинаний, ууу... [**{len(self.bot.tree.get_commands())}** (не считая подкоманд)]',
            url="https://discord.gg/43zapTjgvm",
            description=description,
            view=view,
        ))

    @help.autocomplete('command')
    async def help_autocomplete(self, inter: discord.Interaction[Any], current: str) -> list[app_commands.Choice[str]]:
        current = current.lower().lstrip('/')
        names = sorted(c.qualified_name for c in self.all_commands(inter.guild))
        return [app_commands.Choice(name=f'/{n}', value=n) for n in names if current in n][:25]


async def setup(bot: Any) -> None:
    await bot.add_cog(Help(bot))
