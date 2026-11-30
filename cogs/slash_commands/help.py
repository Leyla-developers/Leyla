from typing import List, Optional

import discord
from discord import app_commands
from discord.ext import commands

from Tools.exceptions import CustomError
from Tools.help import Views, visible_cogs, generate_options, command_usage
from Tools.interactions import send


class Help(commands.Cog, name='помощь'):

    hidden = True

    def __init__(self, bot):
        self.bot = bot

    def all_commands(self, guild: Optional[discord.abc.Snowflake]) -> List[app_commands.Command]:
        """Все слэш-команды (без групп), доступные на этом сервере."""
        top_level = list(self.bot.tree.get_commands())

        if guild is not None:
            top_level += self.bot.tree.get_commands(guild=guild)

        result = []
        for command in top_level:
            if isinstance(command, app_commands.Group):
                result.extend(c for c in command.walk_commands() if isinstance(c, app_commands.Command))
            elif isinstance(command, app_commands.Command):
                result.append(command)

        return result

    @app_commands.command(name='help', description='Книжка заклинаний — список моих команд')
    @app_commands.describe(command='Команда, по которой нужна справка')
    async def help(self, inter: discord.Interaction, command: Optional[str] = None):
        cogs = visible_cogs(self.bot)
        view = Views(inter.user, generate_options(cogs), self.bot)

        if command is not None:
            name = command.strip().lstrip('/').lower()
            found = discord.utils.get(self.all_commands(inter.guild), qualified_name=name)

            if found is None:
                raise CustomError(f"Я не нашла такой команды, как **{command}**! Проверьте правильность написания команды.")

            embed = await self.bot.embeds.simple(
                title=f'Справка по заклинанию /{found.qualified_name}',
                description=found.description,
            )
            embed.add_field(name='Правильное использование', value=f'`{command_usage(found)}`', inline=False)

            params = [f'**{p.display_name}** — {p.description}' for p in found.parameters if p.description and p.description != '…']
            if params:
                embed.add_field(name='Параметры', value='\n'.join(params), inline=False)

            return await send(inter, embed=embed, view=view)

        embed = await self.bot.embeds.simple(
            title=f'Книжка заклинаний, ууу... [**{len(self.bot.tree.get_commands())}** (не считая подкоманд)]',
            url="https://discord.gg/43zapTjgvm",
            description="Выберите категорию в меню ниже или напишите `/help команда`, чтобы узнать подробнее о конкретной команде.\n",
        )

        for cog in cogs:
            cog_name = cog.qualified_name.capitalize() if not cog.qualified_name == 'nsfw' else cog.qualified_name.upper()
            embed.description = embed.description + ' ' + f'`{cog_name}`'

        await send(inter, embed=embed, view=view)

    @help.autocomplete('command')
    async def help_autocomplete(self, inter: discord.Interaction, current: str) -> List[app_commands.Choice[str]]:
        current = current.lower().lstrip('/')
        names = sorted(c.qualified_name for c in self.all_commands(inter.guild))
        return [app_commands.Choice(name=f'/{n}', value=n) for n in names if current in n][:25]


async def setup(bot):
    await bot.add_cog(Help(bot))
