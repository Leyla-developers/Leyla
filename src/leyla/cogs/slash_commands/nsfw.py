from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, cast

import discord
from discord import app_commands
from discord.ext import commands

from leyla.tools.exceptions import is_nsfw
from leyla.tools.interactions import send

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class NSFW(commands.Cog, name="nsfw", description="NSFW команды, что-то ещё?"):
    COG_EMOJI = "🥵"
    NSFW_DESCRIPTIONS: ClassVar[dict[str, str]] = {
        'Жопки :³ (ass)': 'ass',
        'БДСМ (Асуждаю) (bdsm)': 'bdsm',
        'Кам) (cum)': 'cum',
        'Девушки-доминаторы (femdom)': 'femdom',
        'Хентай (hentai)': 'hentai',
        '×Агрессивные звуки осуждения... Наверное× (incest)': 'incest',
        'Др×чат девочки, др×чат мальчики (masturbation)': 'masturbation',
        'Ну типа... Напишите моему разработчику в лс, что это(((((( (ero)': 'ero',
        'Оргия (orgy)': 'orgy',
        'Девочка и девочка, и девочка... *Переполнение рекурсии* (yuri)': 'yuri',
        'Что это (pantsu)': 'pantsu',
        'Очко (очки) (glasses)': 'glasses',
        'Работа ручками (handjob)': 'handjob',
        'Блоуджоб (blowjob)': 'blowjob',
        'Работа грудью, что))) (boobjob)': 'boobjob',
        'Просто грудь (boobs)': 'boobs',
        'Ношшшшшшшшки (footjob)': 'footjob',
        'Ещё больше хентая (hentai gifs)': 'gif',
        'Ахегао, что ещё говорить? (ahegao)': 'ahegao',
        'Школьницы и не только... (uniform)': 'uniform',
        'Щупальца (tentacles)': 'tentacles',
        'Бёдра (thighs)': 'thighs',
        'Кошко-девочки (nsfw neko)': 'nsfwNeko',
        'Юбочки (zettai ryouiki)': 'zettaiRyouiki',
    }

    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @app_commands.command(description='Ну... Это было неплохо.')
    @app_commands.choices(choice=[app_commands.Choice(name=x, value=x) for x in NSFW_DESCRIPTIONS])
    @is_nsfw()
    async def nsfw(self, inter: discord.Interaction[Any], choice: str) -> None:
        category = self.NSFW_DESCRIPTIONS.get(choice)
        if category is None:
            return

        bot = cast("Leyla", inter.client)
        async with bot.http_session().get(f'https://hmtai.hatsunia.cfd/nsfw/{category}') as response:
            data = cast("dict[str, str]", await response.json())

        view = await bot.embeds.simple(
            image=data.get('url')
        )
        await send(inter, view=view)


async def setup(bot: Leyla) -> None:
    await bot.add_cog(NSFW(bot))
