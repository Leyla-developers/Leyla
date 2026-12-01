from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import discord
from discord import app_commands
from discord.ext import commands

from leyla.services import waifu_pics
from leyla.tools.interactions import send
from leyla.tools.update_changer import updated_username

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

RP_DESCRIPTIONS: dict[str, str] = {
    'pat': 'Погладил(-а) {user}',
    'hug': 'Обнял(-а) {user}',
    'kiss': 'Поцеловал(-а) {user}',
    'lick': 'Облизнул(-а) {user}',
    'cuddle': 'Прижал(-а) к себе {user}',
    'handhold': 'Взял(-а) за руку {user}',
    'nom': 'Покормил(-а) {user}',
    'slap': 'Дал(-а) пощечину {user}',
    'bite': 'Сделал(-а) кусь {user}',
    'highfive': 'Дал(-а) пять {user}'
}

RP_DESCRIPTIONS_MYSELF: dict[str, str] = {
    'pat': 'Погладил(-а) себя',
    'hug': 'Обнял(-а) себя',
    'kiss': 'Поцеловал(-а) себя',
    'lick': 'Облизнул(-а) себя',
    'cuddle': 'Прижал(-а) себя к себе',
    'handhold': 'Взял(-а) себя за руку',
    'nom': 'Покормил(-а) себя',
    'slap': 'Дал(-а) себе пощёчину',
    'bite': 'Укусил(-а) себя',
    'highfive': 'Дал(-а) себе пять'
}

RP_DESCRIPTIONS_LEYLA: dict[str, str] = {
    'pat': 'Погладил(-а) {user}',
    'hug': 'Обнял(-а) {user}',
    'kiss': 'Поцеловал(-а) {user}',
    'lick': 'Облизнул(-а) {user}',
    'cuddle': 'Прижал(-а) к себе {user}',
    'handhold': 'Взял(-а) за руку {user}',
    'nom': 'Покормил(-а) {user}',
    'slap': 'Дал(-а) пощечину {user}',
    'bite': 'Ай... За шо? qwq',
    'highfive': '🖐️'
}


class RP(commands.Cog, name="ролевые игры", description="Люблю РП. :р"):

    COG_EMOJI = '🎭'

    def __init__(self, bot: Leyla) -> None:
        self.bot = bot

    @app_commands.command(description='Взаимодействовать с пользователем')
    @app_commands.choices(choice=[app_commands.Choice(name=x, value=x) for x in RP_DESCRIPTIONS])
    async def rp(
        self,
        inter: discord.Interaction[Any],
        choice: str,
        user: discord.User | None = None
    ) -> None:
        target: discord.User | discord.Member = user or inter.user
        await inter.response.defer()

        bot = cast("Leyla", inter.client)
        descriptions = (
            RP_DESCRIPTIONS_MYSELF
            if target == inter.user
            else RP_DESCRIPTIONS_LEYLA
            if bot.user is not None and target == bot.user
            else RP_DESCRIPTIONS
        )
        view = await bot.embeds.simple(
            description=f'***{descriptions[choice].format(user=updated_username(target))}***',
            image=await waifu_pics.get_image('sfw', choice, bot.http_session())
        )
        await send(inter, view=view)


async def setup(bot: Leyla) -> None:
    await bot.add_cog(RP(bot))
