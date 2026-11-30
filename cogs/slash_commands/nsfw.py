import discord
from discord import app_commands
from discord.ext import commands

from Tools.exceptions import is_nsfw
from Tools.interactions import send


class NSFW(commands.Cog, name="nsfw", description="NSFW команды, что-то ещё?"):
    COG_EMOJI = "🥵"
    NSFW_DESCRIPTIONS = {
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
        'Ношшшшшшшшшки (footjob)': 'footjob',
        'Ещё больше хентая (hentai gifs)': 'gif',
        'Ахегао, что ещё говорить? (ahegao)': 'ahegao',
        'Школьницы и не только... (uniform)': 'uniform',
        'Щупальца (tentacles)': 'tentacles',
        'Бёдра (thighs)': 'thighs',
        'Кошко-девочки (nsfw neko)': 'nsfwNeko',
        'Юбочки (zettai ryouiki)': 'zettaiRyouiki',
    }

    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(description='Ну... Это было неплохо.')
    @app_commands.choices(choice=[app_commands.Choice(name=x, value=x) for x in NSFW_DESCRIPTIONS.keys()])
    @is_nsfw()
    async def nsfw(self, inter: discord.Interaction, choice: str):
        async with inter.client.session.get(f'https://hmtai.hatsunia.cfd/nsfw/{self.NSFW_DESCRIPTIONS.get(choice)}') as response:
            data = await response.json()

        embed = await inter.client.embeds.simple(
            image=data['url']
        )
        await send(inter, embed=embed)


async def setup(bot: commands.Bot):
    await bot.add_cog(NSFW(bot))
