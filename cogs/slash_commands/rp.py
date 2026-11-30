from typing import Optional

import discord
from discord import app_commands
from discord.ext import commands

from services import waifu_pics
from Tools.update_changer import updated_username
from Tools.interactions import send


RP_DESCRIPTIONS = {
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

RP_DESCRIPTIONS_MYSELF = {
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

RP_DESCRIPTIONS_LEYLA = {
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

    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(description='Взаимодействовать с пользователем')
    @app_commands.choices(choice=[app_commands.Choice(name=x, value=x) for x in RP_DESCRIPTIONS.keys()])
    async def rp(
        self,
        inter: discord.Interaction,
        choice: str,
        user: Optional[discord.User] = None
    ):
        user = user or inter.user
        await inter.response.defer()
        descriptions = RP_DESCRIPTIONS if user != inter.user and user != inter.client.user else RP_DESCRIPTIONS_MYSELF if user == inter.user else RP_DESCRIPTIONS_LEYLA
        embed = await inter.client.embeds.simple(
            description=f'***{descriptions[choice].format(user=updated_username(user))}***',
            image=await waifu_pics.get_image('sfw', choice)
        )
        await send(inter, embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(RP(bot))
