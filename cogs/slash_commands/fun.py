from asyncio import sleep
from io import BytesIO
from typing import Literal, Optional
from random import randint, choices
from string import punctuation
from threading import Thread

import discord
from discord import app_commands
from discord.ext import commands
import blurplefier

from Tools.exceptions import CustomError
from Tools.images import ship_image
from Tools.interactions import send
from services import waifu_pics

OVERLAY_DESCRIPTIONS = {
    'jail': '`{0}` За шо сидим?',
    'wasted': 'R.I.P. `{0}` погиб(-ла) смертью храбрых :D',
    'gay': '🤭',
    'triggered': 'ВЫАЫВОАЫАОЫВАЫВАРЫРАВЫРАЛО'
}


class FunSlashCommands(commands.Cog, name="развлечения", description="Всякие там развлекающие команды, да."):

    COG_EMOJI = "⚽"

    def __init__(self, bot) -> None:
        self.bot = bot


    def word_game_validator(self, message: discord.Message, author: discord.Member):
        check = lambda x: ''.join([i for i in x if i not in ' '.join(punctuation).split()])
        return check(message.replace('ъ', '').replace('ь', '').replace(' ', '')), author


    @app_commands.command(description="Случайное число от a до b")
    @app_commands.describe(a="Первое число", b="Второе число")
    async def random(self, inter: discord.Interaction, a: int, b: int):
        if b < a or a == b:
            raise CustomError('Второе число не должно быть равно первому либо быть меньше чем оно owo')

        await send(inter, f'Выпавшее число: {randint(a, b)}')

    @app_commands.command(
        name='avatar-overlay',
        description="Накладывает разные эффекты на аватар."
    )
    @app_commands.describe(overlay='выберите наложение', user='Выберите пользователя')
    async def overlay_image(
        self,
        inter: discord.Interaction,
        overlay: Literal['wasted', 'jail', 'comrade', 'gay', 'glass', 'passed', 'triggered', 'blurple'],
        user: Optional[discord.User] = None
    ):
        user = user or inter.user

        if overlay == 'blurple':
            input_bytes = await user.display_avatar.read()
            extension, blurplefied_bytes = blurplefier.convert_image(
                input_bytes, blurplefier.Methods.CLASSIC
            )
            avatar_bytes = BytesIO(blurplefied_bytes)

            await send(inter, file=discord.File(avatar_bytes, filename=f'blurplefied_file.{extension}'))
        else:
            async with inter.client.session.get(f'https://some-random-api.ml/canvas/{overlay}?avatar={user.display_avatar.url.replace("gif", "png")}') as response:
                data = await response.read()
                image_bytes = BytesIO(data)
                image_filename = f'overlay.{"png" if overlay != "triggered" else "gif"}'
                embed = await inter.client.embeds.simple(title=OVERLAY_DESCRIPTIONS.get(overlay).format(user) if overlay in OVERLAY_DESCRIPTIONS else None, image=f'attachment://{image_filename}')
                await send(inter, embed=embed, file=discord.File(image_bytes, filename=image_filename))

    @app_commands.command(
        name='anime-girl',
        description="Аниме тянки"
    )
    @app_commands.describe(choice='Выберите девАтЬку owo')
    async def anime_girl(self, inter: discord.Interaction, choice: Literal['megumin', 'shinobu', 'awoo', 'neko', 'poke']):
        embed = await inter.client.embeds.simple(title=f'{choice.title()} OwO', image=await waifu_pics.get_image('sfw', choice.lower()))
        return await send(inter, embed=embed)

    @app_commands.command(name="ship", description="Создание шип-картинки")
    async def ship_not_ship(
        self,
        inter: discord.Interaction,
        user_one: discord.User,
        second_user: discord.User
    ):
        await inter.response.defer()
        percentage = randint(1, 100)
        get_image = ship_image(percentage, user_one, second_user)
        file = discord.File(get_image.image_bytes, 'ship_img.png')

        await send(
            inter,
            embed=await inter.client.embeds.simple(
                title=f'*Толкнула {user_one.name} на {second_user.name}* <:awww:878155710796550145>' if percentage > 30 else 'Хрусь 💔',
                image='attachment://ship_img.png'
            ), file=file
        )

    @app_commands.command(
        name="russian-roulette",
        description="Мой хозяин научил меня пользоваться револьвером"
    )
    async def fun_russian_roulette(self, inter: discord.Interaction, join_or_start_game: Literal['Начать', 'Присоединиться']):
        user_choice = {
            'Начать': 1,
            'Присоединиться': 2
        }
        db = inter.client.config.DB.russian_roulette

        if user_choice[join_or_start_game] == 1:
            if await db.count_documents({"_id": inter.guild.id, "status": 0}) == 0: # "status": 0 = набор игроков, игра не началась. "status": 1 = игра началась
                await db.insert_one({"_id": inter.guild.id, "status": 0, "users": [], "queue": [inter.user.id], "host": inter.user.id})
                await send(
                    inter,
                    embed=await inter.client.embeds.simple(
                        title='Русская рулетка',
                        description="Новая игра начата! Ждём людей. Есть минута на подключение, если не будет хотя бы одного игрока - игра будет отменена"
                    )
                )
                await sleep(60)

                data = await db.find_one({"_id": inter.guild.id})

                if len(data['users']) > 0:
                    await send(inter, f'Игра началась! {inter.user.mention} ваш ход! (Игра будет длиться 600 секунд (10 минут))\nНужно ввести `выстрел`, чтоб сделать ход.')
                    await sleep(600)
                    await db.delete_one({"_id": inter.guild.id})
                else:
                    await send(inter, "Игра была отменена. Недостаточно участников.")
                    await db.delete_one({"_id": inter.guild.id})
            else:
                game_status = await db.find_one({"_id": inter.user.id})

                if game_status['status'] == 0:
                    await send(
                        inter,
                        embed=await inter.client.embeds.simple(
                            title='Русская рулетка',
                            description="На сервере уже есть действующее лобби, вы можете подключиться к нему!"
                        )
                    )
                else:
                    await send(
                        inter,
                        embed=await inter.client.embeds.simple(
                            title='Русская рулетка',
                            description="На сервере уже есть действующее лобби, дождитесь окончания игры!"
                        )
                    )
        else:
            if await db.count_documents({"_id": inter.guild.id, "status": 0}) == 0:
                await send(inter, 'На сервере нет действующих лобби, вы можете попробовать создать новое!')
            else:
                data = await db.find_one({"_id": inter.guild.id})

                if data['host'] == inter.user.id:
                    await send(inter, "Вы - хостер игры. Просто ожидайте чьего-нибудь подключения.")
                else:
                    await send(inter, "Поздравляю! Вы вступили в игру, ожидайте.")
                    await db.update_one({"_id": inter.guild.id}, {"$push": {"users": inter.user.id}})

    @app_commands.command(
        name="rps",
        description="Классическая для многих игра: камень, ножницы, бумага",
    )
    async def fun_rps(self, inter: discord.Interaction, user_choice: Literal['камень', 'ножницы', 'бумага']):
        variants = {'ножницы': 'бумага', 'камень': 'ножницы', 'бумага': 'камень'}
        bot_choice = ''.join(choices(list(variants.keys()), weights=[50, 30, 35], k=1))

        if user_choice == variants[bot_choice]:
            await send(inter, f'Я победила u-u! Мой выбор был: `{bot_choice}`')
        else:
            await send(inter, f'Ты победил(-а) (. Мой выбор был: `{bot_choice}`' if bot_choice != user_choice else f'Ничья, никто не победил 😅\n ||{user_choice} - {bot_choice}||')

    @commands.Cog.listener('on_message')
    async def russian_roulette_event(self, message):
        db = self.bot.config.DB.russian_roulette

        if await db.count_documents({"_id": message.guild.id}) == 0:
            return

        data = await db.find_one({"_id": message.guild.id})
        n = randint(1, 2) # 1 - выжил, 2 - нет

        if message.author.id in data['users'] or message.author.id in data['queue']:
            if data['queue'][0] == message.author.id:
                if message.content.lower() == "выстрел":
                    get_last_user_id = data['users'][-1]
                    if n == 1:
                        await message.channel.send(f'{message.author.mention} тебе повезло. Следующий! {message.guild.get_member(get_last_user_id).mention}')
                        await db.update_one({"_id": message.guild.id}, {"$pull": {'queue': message.author.id}})
                        await db.update_one({"_id": message.guild.id}, {"$push": {'queue': get_last_user_id}})
                        await db.update_one({"_id": message.guild.id}, {"$pull": {'users': get_last_user_id}})
                        await db.update_one({"_id": message.guild.id}, {"$push": {'users': message.author.id}})
                    else:
                        await db.update_one({"_id": message.guild.id}, {"$pull": {'queue': message.author.id}})
                        await db.update_one({"_id": message.guild.id}, {"$push": {'queue': get_last_user_id}})
                        await db.update_one({"_id": message.guild.id}, {"$pull": {'users': get_last_user_id}})

                        updated_data = await db.find_one({"_id": message.guild.id})

                        if len(updated_data['users']) + len(updated_data['queue']) == 1:
                            await message.channel.send(f'Игра окончена! Победитель: {message.guild.get_member(updated_data["queue"][0]).mention}')
                            await db.delete_one({"_id": message.guild.id})
                        else:
                            await message.channel.send(f'Застрелился(-ась) {message.author.mention}. Помянем. Следующий! {message.guild.get_member(get_last_user_id).mention}')

    @commands.Cog.listener('on_message')
    async def word_game_event(self, message):
        db = self.bot.config.DB.word_game

        if await db.count_documents({"_id": message.guild.id}) == 0:
            return

        data = db.find_one({'_id': message.guild.id})

        if message.channel.id == dict(await data)['channel']:
            if len([i async for i in message.channel.history()]) == 0:
                return

            if len([i async for i in message.channel.history()]) == 1:
                return

            last_message = [i async for i in message.channel.history()][1]
            msg = self.word_game_validator(last_message.content, last_message.author)

            if len(message.attachments) > 0:
                Thread(target=await message.delete()).run()

            if message.content[0].lower() != msg[0][-1].lower() or message.author.id == msg[-1].id:
                Thread(target=await message.delete()).run()


async def setup(bot):
    await bot.add_cog(FunSlashCommands(bot))
