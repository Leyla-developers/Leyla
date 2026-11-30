import platform
import sys
import asyncio
import re
import random
from datetime import datetime
from typing import Optional
from contextlib import suppress

import discord
import psutil
from discord import app_commands
from discord.ext import commands

from core.classes.another_embeds import Field, Footer
from Tools.update_changer import updated_username
from Tools.interactions import send


class ProfileMenu(discord.ui.Select):
    def __init__(self, user):
        self.user = user
        super().__init__(
            placeholder="Выбрать пол",
            custom_id='gender',
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(label='Мужской'),
                discord.SelectOption(label='Женский')
            ]
        )

    async def callback(self, inter: discord.Interaction):
        ru_to_eng = {
            'Мужской': "male",
            'Женский': "female"
        }

        db = inter.client.config.DB.gender

        if self.user.id == inter.user.id:
            if await db.count_documents({"_id": inter.user.id}) > 0:
                await db.update_one({"_id": inter.user.id}, {"$set": {"gender": ru_to_eng[self.values[0]]}})
            else:
                await db.insert_one({"_id": inter.user.id, "gender": ru_to_eng[self.values[0]]})

            await send(inter, 'Пол был указан.', ephemeral=True)
        else:
            await send(inter, 'Не пытайтесь поменять пол другим', ephemeral=True)


class MessageUtilities(commands.Cog, name='утилиты', description="Всякие ненужные, а может быть, и, вспомогательные команды"): # type: ignore

    def __init__(self, bot):
        self.bot = bot

    COG_EMOJI = '🔧'


    @app_commands.command(name="afk", description="Встали в афк? Ну ладно, подождём.")
    @app_commands.describe(reason="Причина")
    async def message_utilities_afk_command(self, inter: discord.Interaction, reason: Optional[str] = None):
        if await self.bot.config.DB.afk.count_documents({"guild": inter.guild.id, "member": inter.user.id}) == 0:
            await self.bot.config.DB.afk.insert_one({"guild": inter.guild.id, "member": inter.user.id,
                                                     "reason": reason if reason else "Без причины",
                                                     "time": datetime.now()})

        await send(
            inter,
            embed=await self.bot.embeds.simple(
                description=f"Я поставила вас в список AFK, ждём вашего возвращения :relaxed:\nПричина: {reason if reason else 'Без причины'}"
            )
        )

    @app_commands.command(name="stats", description="Статистика бота")
    async def message_utilities_stats(self, inter: discord.Interaction):
        shard_names = {
            '0': 'Стелла',
            '1': 'Кристина',
            '2': 'Виктория',
            '3': 'Клэр'
        }
        guilds_info = (
            f"Количество серверов: **{len(self.bot.guilds)}**",
            f"Количество пользователей: **{len(self.bot.users)}**",
            f"Количество стикеров: **{len(self.bot.stickers)}**",
            f"Количество эмодзи: **{len(self.bot.emojis)}**",
        )
        about_me_info = (
            f"Я создана: **13 июля, 2021 года.**",
            f"[Мой сервер поддержки](https://discord.gg/43zapTjgvm)",
            f"Операционная система: **{platform.platform()}**",
            f"Язык программирования: **Python {platform.python_version()}**"
        )
        other_info = (
            f"Мой ID: **{self.bot.user.id}**",
            f"Количество слэш команд: **{len(self.bot.tree.get_commands())}**",
            f"Количество обычных команд: **{len([i for i in self.bot.commands if not i.name == 'jishaku' and not i.name == 'justify'])}**",
            f"Задержка: **{round(self.bot.latency*1000, 2)}ms**",
            f"RAM: **{psutil.virtual_memory().percent}%**",
            f"CPU: **{psutil.Process().cpu_percent()}%**",
            f"Кластеров: **{len(self.bot.shards)}**",
        )
        embed = await self.bot.embeds.simple(
            title=f"Моя статистика и информация обо мне | Кластер сервера: {shard_names.get(str(inter.guild.shard_id), inter.guild.shard_id) if inter.guild else '—'}",
            description=f"Время, сколько я работаю - <t:{round(self.bot.uptime.timestamp())}:R> - ||спасите... ***моргнула 3 раза***||",
            url="https://leylabot.ml/",
            fields=[
                {"name": "Информация о серверах", "value": '\n'.join(guilds_info), "inline": True},
                {"name": "Информация про меня", "value": '\n'.join(about_me_info), "inline": True},
                {"name": "Всё прочее", "value": '\n'.join(other_info), "inline": True}
            ],
            footer={"text": f"Мой создатель: {', '.join([updated_username(self.bot.get_user(i)) for i in self.bot.owner_ids])}", "icon_url": self.bot.user.display_avatar.url}
        )

        await send(inter, embed=embed)

    @app_commands.command(name="profile", description="Информация о вас во мне, как бы странно это не звучало")
    @app_commands.describe(user="Пользователь (по умолчанию — вы)")
    async def message_utilities_profile(self, inter: discord.Interaction, user: Optional[discord.User] = None):
        user = user or inter.user

        if inter.user.id == user.id:
            view = discord.ui.View()

            view.add_item(discord.ui.Button(label='Указать биографию', style=discord.ButtonStyle.blurple, custom_id='bio_btn'))
            view.add_item(discord.ui.Button(label='Указать возраст', style=discord.ButtonStyle.blurple, custom_id='age_btn'))
            view.add_item(ProfileMenu(user=user))

        warns_count = await self.bot.config.DB.warns.count_documents({"member": user.id})
        warns_guild_count = await self.bot.config.DB.warns.count_documents({"guild": inter.guild.id, "member": user.id})

        gender = {
            'male': "Мужской",
            'female': "Женский"
        }
        gender_db = self.bot.config.DB.gender

        if await gender_db.count_documents({'_id': user.id}) > 0:
            get_gender = gender[dict(await gender_db.find_one({"_id": user.id}))['gender']]
        else:
            get_gender = 'Не указан'

        if await self.bot.config.DB.marries.count_documents({'$or': [{'_id': user.id}, {'mate': user.id}]}) > 0:
            data = await self.bot.config.DB.marries.find_one({'$or': [{'_id': user.id}, {'mate': user.id}]})
            key = {v:k for k, v in data.items()}[user.id]
            married_user = await self.bot.fetch_user(int(data['_id'] if key == 'mate' else data['mate']))
            marry_data = updated_username(married_user)
        else:
            marry_data = 'Нет пары'

        if await self.bot.config.DB.badges.count_documents({"_id": user.id}) > 0:
            badge_data = ' '.join(dict(await self.bot.config.DB.badges.find_one({"_id": user.id}))['badges'])
        else:
            badge_data = 'Значков нет'

        level_data = await self.bot.config.DB.levels.find_one({"guild": inter.guild.id, "member": user.id})

        if await self.bot.config.DB.levels.find_one({"_id": inter.guild.id}):
            if user.bot:
                levels = 'У ботов нет рангов('
            else:
                levels = f'LVL: {level_data["lvl"]}\nXP: {level_data["xp"]} / {5*(level_data["lvl"]**2)+50*level_data["lvl"]+100}'
        else:
            levels = 'Выключено'

        bio_and_age = lambda x: self.bot.config.DB.get_collection(x)

        if await bio_and_age('bio').count_documents({"guild": inter.guild.id, "member": user.id}) > 0:
            data = await bio_and_age('bio').find_one({"guild": inter.guild.id, "member": user.id})
            bio = data['bio']
        else:
            bio = 'Биография не указана'

        if await bio_and_age('age').count_documents({"_id": user.id}) > 0:
            data = await bio_and_age('age').find_one({"_id": user.id})

            age = data['age']
        else:
            age = 'Возраст не указан'

        embed = self.bot.embed(
            title=f'Профиль {user.name}',
            description=bio,
            thumbnail=user.display_avatar.url,
            footer=Footer(
                text='Всё защищено, правда-правда!',
                icon_url=self.bot.user.avatar.url
            )
        )

        embed.field(name='Уровни', value=levels, inline=True)
        embed.field(name='Предупреждений', value=f'Сервер: {warns_guild_count} | Глобально: {warns_count}', inline=True)
        embed.field(name='Статус в боте', value='Разработчик' if user.id in self.bot.owner_ids else 'Это я! <:AVAVVAVA:919119257063792670>' if user.id == self.bot.user.id else 'Пользователь', inline=True)
        embed.field(name='Вторая половинка', value=str(marry_data), inline=True)
        embed.field(name='Пол', value=get_gender, inline=True)
        embed.field(name='Возраст', value=age, inline=True)

        if badge_data != 'Значков нет':
            embed.field(name='Значки', value=badge_data, inline=True)

        if inter.user.id == user.id:
            await send(
                inter,
                embed=embed.start(),
                view=view
            )

            await asyncio.sleep(60) # timeout от View не работает(

            view.children[0].disabled = True # type: ignore
            view.children[1].disabled = True # type: ignore
            view.children[2].disabled = True # type: ignore

            await inter.edit_original_response(view=view)
        else:
            await send(inter, embed=embed.start())


    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction):
        # В discord.py нет события on_button_click — ловим нажатия кнопок через on_interaction
        if inter.type is not discord.InteractionType.component:
            return

        custom_id = (inter.data or {}).get('custom_id')
        bio_and_age = lambda x: self.bot.config.DB.get_collection(x)

        if custom_id == 'bio_btn':
            await send(inter, 'Напишите в чат вашу замечательную биографию! У вас есть 10 минут')

            with suppress(asyncio.TimeoutError):
                msg = await self.bot.wait_for('message', check=lambda x: x.author.id == inter.user.id and x.channel.id == inter.channel.id, timeout=600)

                if len(msg.content) > 2048:
                    await send(inter, 'Слишком длинная биография, попробуй меньше **2048** символов!')
                else:
                    if await bio_and_age('bio').count_documents({"guild": inter.guild.id, "member": inter.user.id}) == 0:
                        await self.bot.config.DB.bio.insert_one({"guild": inter.guild.id, "member": inter.user.id, "bio": msg.content})
                    else:
                        await self.bot.config.DB.bio.update_one({"guild": inter.guild.id, "member": inter.user.id}, {"$set": {"bio": msg.content}})

                    await msg.add_reaction('✅')

        if custom_id == 'age_btn':
            await send(inter, 'Введите в чат Ваш возраст. У вас минута')

            with suppress((ValueError, asyncio.TimeoutError)):
                age_msg = await self.bot.wait_for('message', check=lambda x: x.author.id == inter.user.id and isinstance(int(x.content), int), timeout=60)

                if int(age_msg.content) < 13:
                    await send(inter, 'В смысле ты младше 13? Что ты тут делаешь?')
                elif int(age_msg.content) >= 120:
                    await send(inter, 'Тиво-тиво? Сколько-сколько лет?')
                else:
                    if await bio_and_age('age').count_documents({"_id": inter.user.id}) == 0:
                        await self.bot.config.DB.age.insert_one({"_id": inter.user.id, "age": age_msg.content})
                    else:
                        await self.bot.config.DB.age.update_one({"_id": inter.user.id}, {"$set": {"age": age_msg.content}})

                    await age_msg.add_reaction('✅')

    @app_commands.command(name='joke', description='Не смешно. Не смеёмся')
    async def message_utilities_joke(self, inter: discord.Interaction):
        await inter.response.defer()
        response = await self.bot.session.get(f'https://millionstatusov.ru/umor/page-{random.randint(1, 523)}.html')
        data = await response.read()

        data = data.decode('utf-8')
        quote = random.choice([i.strip() for i in re.findall(r'(?s)class="(?:t0|cont_text)">(.*?)<', data)])

        await send(inter, quote)

    @app_commands.command(
        name="idea",
        description="Предложить идею, которая придёт на сервер поддержки"
    )
    @app_commands.describe(text="Сама идея")
    async def message_utilities_idea(self, inter: discord.Interaction, text: str):
        channel = self.bot.get_channel(864408517237800980)
        message = await channel.send(f'Пришла новая идея от: **{inter.user.name}**\nС сервера: **{inter.guild.name if inter.guild else "ЛС"}**\n\nСама идея: {text}')
        await message.add_reaction('👍')
        await message.add_reaction('👎')
        await send(inter, 'Идея отправлена на [сервер поддержки](https://discord.gg/43zapTjgvm), спасибо!', ephemeral=True)


async def setup(bot):
    await bot.add_cog(MessageUtilities(bot))
