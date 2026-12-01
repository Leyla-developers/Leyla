from asyncio import sleep
from io import BytesIO
from random import choices, randint
from string import punctuation
from threading import Thread
from typing import TYPE_CHECKING, Any, Literal, cast

import discord
from discord import app_commands
from discord.ext import commands

from leyla.services import waifu_pics
from leyla.tools import blurplefier
from leyla.tools.exceptions import CustomError
from leyla.tools.images import ship_image
from leyla.tools.interactions import send
from leyla.tools.ui import message as ui_message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

OVERLAY_DESCRIPTIONS = {
    'jail': '`{0}` За шо сидим?',
    'wasted': 'R.I.P. `{0}` погиб(-ла) смертью храбрых :D',
    'gay': '🤭',
    'triggered': 'ВЫАЫВОАЫАОЫВАЫВАРЫРАВЫРАЛО'
}


class FunSlashCommands(commands.Cog, name="развлечения", description="Всякие там развлекающие команды, да."):

    COG_EMOJI = "⚽"

    def __init__(self, bot: "Leyla") -> None:
        self.bot = bot

    def word_game_validator(self, message: str, author: discord.abc.User) -> tuple[str, discord.abc.User]:
        def check(content: str) -> str:
            return ''.join([i for i in content if i not in ' '.join(punctuation).split()])

        return check(message.replace('ъ', '').replace('ь', '').replace(' ', '')), author

    @app_commands.command(description="Случайное число от a до b")
    @app_commands.describe(a="Первое число", b="Второе число")
    async def random(self, inter: discord.Interaction[Any], a: int, b: int) -> None:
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
        inter: discord.Interaction[Any],
        overlay: Literal['wasted', 'jail', 'comrade', 'gay', 'glass', 'passed', 'triggered', 'blurple'],
        user: discord.User | None = None
    ) -> None:
        target_user = user or inter.user
        client = cast("Leyla", inter.client)

        if overlay == 'blurple':
            input_bytes = await target_user.display_avatar.read()
            extension, blurplefied_bytes = blurplefier.convert_image(
                input_bytes, blurplefier.Methods.CLASSIC
            )
            avatar_bytes = BytesIO(blurplefied_bytes)

            await send(inter, file=discord.File(avatar_bytes, filename=f'blurplefied_file.{extension}'))
        else:
            if client.session is None:
                return

            async with client.session.get(f'https://some-random-api.ml/canvas/{overlay}?avatar={target_user.display_avatar.url.replace("gif", "png")}') as response:
                data = await response.read()
                image_bytes = BytesIO(data)
                image_filename = f'overlay.{"png" if overlay != "triggered" else "gif"}'
                overlay_title = OVERLAY_DESCRIPTIONS[overlay].format(target_user) if overlay in OVERLAY_DESCRIPTIONS else None
                view = await client.embeds.simple(title=overlay_title, image=f'attachment://{image_filename}')
                await send(inter, view=view, file=discord.File(image_bytes, filename=image_filename))

    @app_commands.command(
        name='anime-girl',
        description="Аниме тянки"
    )
    @app_commands.describe(choice='Выберите девАтЬку owo')
    async def anime_girl(self, inter: discord.Interaction[Any], choice: Literal['megumin', 'shinobu', 'awoo', 'neko', 'poke']) -> None:
        client = cast("Leyla", inter.client)

        if client.session is None:
            return

        view = await client.embeds.simple(title=f'{choice.title()} OwO', image=await waifu_pics.get_image('sfw', choice.lower(), client.session))
        await send(inter, view=view)

    @app_commands.command(name="ship", description="Создание шип-картинки")
    async def ship_not_ship(
        self,
        inter: discord.Interaction[Any],
        user_one: discord.User,
        second_user: discord.User
    ) -> None:
        await inter.response.defer()
        percentage = randint(1, 100)
        ship_card: Any = ship_image(percentage, user_one, second_user)
        file = discord.File(ship_card.image_bytes, 'ship_img.png')

        await send(
            inter,
            view=await cast("Leyla", inter.client).embeds.simple(
                title=f'*Толкнула {user_one.name} на {second_user.name}* <:awww:878155710796550145>' if percentage > 30 else 'Хрусь 💔',
                image='attachment://ship_img.png'
            ), file=file
        )

    @app_commands.command(
        name="russian-roulette",
        description="Мой хозяин научил меня пользоваться револьвером"
    )
    async def fun_russian_roulette(self, inter: discord.Interaction[Any], join_or_start_game: Literal['Начать', 'Присоединиться']) -> None:
        user_choice = {
            'Начать': 1,
            'Присоединиться': 2
        }
        client = cast("Leyla", inter.client)
        guild = inter.guild

        if guild is None:
            return

        db = client.config.db.games.russian_roulette

        if user_choice[join_or_start_game] == 1:
            if await db.count_documents({"_id": guild.id, "status": 0}) == 0: # "status": 0 = набор игроков, игра не началась. "status": 1 = игра началась
                await db.insert_one({"_id": guild.id, "status": 0, "users": [], "queue": [inter.user.id], "host": inter.user.id})
                await send(
                    inter,
                    view=await client.embeds.simple(
                        title='Русская рулетка',
                        description="Новая игра начата! Ждём людей. Есть минута на подключение, если не будет хотя бы одного игрока - игра будет отменена"
                    )
                )
                await sleep(60)

                data = await db.find_one({"_id": guild.id})
                users = data.get('users') if data is not None else None

                if isinstance(users, list) and len(users) > 0:
                    await send(inter, f'Игра началась! {inter.user.mention} ваш ход! (Игра будет длиться 600 секунд (10 минут))\nНужно ввести `выстрел`, чтоб сделать ход.')
                    await sleep(600)
                    await db.delete_one({"_id": guild.id})
                else:
                    await send(inter, "Игра была отменена. Недостаточно участников.")
                    await db.delete_one({"_id": guild.id})
            else:
                game_status = await db.find_one({"_id": inter.user.id})

                if game_status is not None and game_status.get('status') == 0:
                    await send(
                        inter,
                        view=await client.embeds.simple(
                            title='Русская рулетка',
                            description="На сервере уже есть действующее лобби, вы можете подключиться к нему!"
                        )
                    )
                else:
                    await send(
                        inter,
                        view=await client.embeds.simple(
                            title='Русская рулетка',
                            description="На сервере уже есть действующее лобби, дождитесь окончания игры!"
                        )
                    )
        else:
            if await db.count_documents({"_id": guild.id, "status": 0}) == 0:
                await send(inter, 'На сервере нет действующих лобби, вы можете попробовать создать новое!')
            else:
                data = await db.find_one({"_id": guild.id})
                host = data.get('host') if data is not None else None

                if host == inter.user.id:
                    await send(inter, "Вы - хостер игры. Просто ожидайте чьего-нибудь подключения.")
                else:
                    await send(inter, "Поздравляю! Вы вступили в игру, ожидайте.")
                    await db.update_one({"_id": guild.id}, {"$push": {"users": inter.user.id}})

    @app_commands.command(
        name="rps",
        description="Классическая для многих игра: камень, ножницы, бумага",
    )
    async def fun_rps(self, inter: discord.Interaction[Any], user_choice: Literal['камень', 'ножницы', 'бумага']) -> None:
        variants = {'ножницы': 'бумага', 'камень': 'ножницы', 'бумага': 'камень'}
        bot_choice = ''.join(choices(list(variants.keys()), weights=[50, 30, 35], k=1))

        if user_choice == variants[bot_choice]:
            await send(inter, f'Я победила u-u! Мой выбор был: `{bot_choice}`')
        else:
            await send(inter, f'Ты победил(-а) (. Мой выбор был: `{bot_choice}`' if bot_choice != user_choice else f'Ничья, никто не победил 😅\n ||{user_choice} - {bot_choice}||')

    @commands.Cog.listener('on_message')
    async def russian_roulette_event(self, message: discord.Message) -> None:
        guild = message.guild

        if guild is None:
            return

        db = self.bot.config.db.games.russian_roulette

        if await db.count_documents({"_id": guild.id}) == 0:
            return

        data = await db.find_one({"_id": guild.id})

        if data is None:
            return

        queue = data.get('queue')
        users = data.get('users')

        if not isinstance(queue, list) or not isinstance(users, list):
            return

        n = randint(1, 2) # 1 - выжил, 2 - нет
        in_game = message.author.id in users or message.author.id in queue

        if in_game and queue and queue[0] == message.author.id and message.content.lower() == "выстрел":
            get_last_user_id = users[-1]
            next_member = guild.get_member(get_last_user_id) if isinstance(get_last_user_id, int) else None

            if next_member is None:
                return

            if n == 1:
                await message.channel.send(view=ui_message(f'{message.author.mention} тебе повезло. Следующий! {next_member.mention}'))
                await db.update_one({"_id": guild.id}, {"$pull": {'queue': message.author.id}})
                await db.update_one({"_id": guild.id}, {"$push": {'queue': get_last_user_id}})
                await db.update_one({"_id": guild.id}, {"$pull": {'users': get_last_user_id}})
                await db.update_one({"_id": guild.id}, {"$push": {'users': message.author.id}})
            else:
                await db.update_one({"_id": guild.id}, {"$pull": {'queue': message.author.id}})
                await db.update_one({"_id": guild.id}, {"$push": {'queue': get_last_user_id}})
                await db.update_one({"_id": guild.id}, {"$pull": {'users': get_last_user_id}})

                updated_data = await db.find_one({"_id": guild.id})
                updated_users = updated_data.get('users') if updated_data is not None else None
                updated_queue = updated_data.get('queue') if updated_data is not None else None

                if isinstance(updated_users, list) and isinstance(updated_queue, list) and len(updated_users) + len(updated_queue) == 1:
                    winner_id = updated_queue[0] if updated_queue else None
                    winner = guild.get_member(winner_id) if isinstance(winner_id, int) else None

                    if winner is None:
                        return

                    await message.channel.send(view=ui_message(f'Игра окончена! Победитель: {winner.mention}'))
                    await db.delete_one({"_id": guild.id})
                else:
                    await message.channel.send(view=ui_message(f'Застрелился(-ась) {message.author.mention}. Помянем. Следующий! {next_member.mention}'))

    @commands.Cog.listener('on_message')
    async def word_game_event(self, message: discord.Message) -> None:
        guild = message.guild

        if guild is None:
            return

        db = self.bot.config.db.games.word_game

        if await db.count_documents({"_id": guild.id}) == 0:
            return

        data = await db.find_one({'_id': guild.id})
        channel_id = data.get('channel') if data is not None else None

        if message.channel.id == channel_id:
            history = [item async for item in message.channel.history()]

            if len(history) == 0:
                return

            if len(history) == 1:
                return

            last_message = history[1]
            msg = self.word_game_validator(last_message.content, last_message.author)

            if len(message.attachments) > 0:
                Thread(target=await message.delete()).run()

            if message.content[0].lower() != msg[0][-1].lower() or message.author.id == msg[-1].id:
                Thread(target=await message.delete()).run()


async def setup(bot: "Leyla") -> None:
    await bot.add_cog(FunSlashCommands(bot))
