import base64
import re
import json
import random
import typing
import asyncio
import calendar as cld
from io import BytesIO
from os import environ
from typing import Literal, Optional
from bs4 import BeautifulSoup
from urllib.parse import quote
from datetime import datetime, timedelta

import aiohttp
from PIL import Image
from textwrap3 import wrap
from humanize import naturaldelta

import discord
import wikipedia
import emoji as emj
from bs4 import BeautifulSoup
from discord import app_commands
from discord.ext import commands
from discord import SelectOption
from google.translator import GoogleTranslator

from Tools.decoders import Decoder
from Tools.paginator import Paginator
from Tools.links import emoji_converter
from Tools.exceptions import CustomError, is_nsfw
from Tools.interactions import send
from Tools.buttons import CurrencyButton
from Tools.update_changer import updated_username


class WikiDropdown(discord.ui.Select):
    def __init__(self, author: discord.Member, wiki_options: list):
        self.author = author

        options = wiki_options
        super().__init__(
            placeholder="Выберите статью",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="wiki_dropdown"
        )

    async def callback(self, inter: discord.Interaction):
        await inter.response.defer()

        if inter.user.id == self.author.id:
            data = wikipedia.page(title=wikipedia.search(self.values[0])[0])
            embeds = [await inter.client.embeds.simple(title=data.title, url=data.url, description=i) for i in wrap(data.content, 1998)]
            await inter.edit_original_response(embed=embeds[0], view=Paginator(pages=embeds, author=inter.user))
        else:
            await send(inter, 'Не ты вызывал команду!', ephemeral=True)


class Utilities(commands.Cog, name="слэш-утилиты", description="Вроде некоторые команды полезны, хд."):

    COG_EMOJI = "🔧"

    boticord_info_cmd = app_commands.Group(name="bcinfo", description="Вывод информации о сервере с BotiCord")
    utilities_reminder = app_commands.Group(name="reminder", description='Напоминалка')

    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(
        description="Вывод аватара участника"
    )
    async def avatar(self, inter: discord.Interaction, user: Optional[discord.User] = None):
        user = user or inter.user
        formats = [
            f"[PNG]({user.display_avatar.replace(format='png', size=1024).url}) | ",
            f"[JPG]({user.display_avatar.replace(format='jpg', size=1024).url})",
            f" | [GIF]({user.display_avatar.replace(format='gif', size=1024).url})" if user.display_avatar.is_animated() else ""
        ]
        embed = await inter.client.embeds.simple(
            title=f"Аватар {'бота' if user.bot else 'пользователя'} {user.name}",
            description=''.join(formats),
            image=user.display_avatar.url
        )
        await send(inter, embed=embed)

    @app_commands.command(
        description='Перевод в/из азбуки морзе.'
    )
    async def crypter(self, inter: discord.Interaction, decoder: typing.Literal['Морзе', 'Шифр Цезаря'],
                      variant: typing.Literal['crypt', 'decrypt'], text: str):
        if decoder == "Морзе":
            if variant == 'crypt':
                morse = Decoder().to_morse(text)
            elif variant == 'decrypt':
                morse = Decoder().from_morse(text)

            embed = await inter.client.embeds.simple(
                title='Decoder/Encoder морзе.',
                description=morse
            )

        elif decoder == "Шифр Цезаря":
            if variant == 'crypt':
                cezar = ''.join([chr(ord(i) + 3) for i in text])

            elif variant == 'decrypt':
                cezar = ''.join([chr(ord(i) - 3) for i in text])

            embed = await inter.client.embeds.simple(
                title='Decoder/Encoder шифра Цезаря (3).',
                description=' '.join([i for i in cezar.split()])
            )

        await send(inter, embed=embed)

    @app_commands.command(
        description="Вывод информации о гильдии",
    )
    @app_commands.describe(guild="ID или название сервера (по умолчанию — текущий)")
    async def guild(self, inter: discord.Interaction, guild: Optional[str] = None):
        # В discord.py нет типа параметра Guild для слэш-команд — ищем сервер сами
        if guild is None:
            guild = inter.guild
        else:
            query = guild
            guild = inter.client.get_guild(int(query)) if query.isdigit() else discord.utils.get(inter.client.guilds, name=query)

            if guild is None:
                raise commands.GuildNotFound(query)

        channel_ids = sorted(list(i.id for i in guild.channels if not isinstance(i, discord.CategoryChannel)))
        role_ids = sorted(list(i.id for i in guild.roles if i.id != guild.default_role.id and not i.is_integration()))
        member_ids = sorted(list(i.id for i in guild.members if not i.bot))
        last_joined = list(i.mention + ' | ' + f'<t:{round(i.joined_at.timestamp())}:R>' for i in guild.members if i.joined_at == sorted(list(map(lambda x: x.joined_at, list(filter(lambda x: x.id != guild.owner_id, guild.members)))))[-1])
        first_joined = list(i.mention + ' | ' + f'<t:{round(i.joined_at.timestamp())}:R>' for i in guild.members if i.joined_at == sorted(list(map(lambda x: x.joined_at, list(filter(lambda x: x.id != guild.owner_id, guild.members)))))[0]) # Колбаски ^--------------^

        members = (
            f'Ботов: **{len(list(i.id for i in guild.members if i.bot))}**',
            f'Участников (не считая ботов): **{len(list(i.id for i in guild.members if not i.bot))}**',
            f'Участников <:leyla_online:980318029764251679> (считая ботов): **{len(list(filter(lambda x: x.status == discord.Status.online, guild.members)))}**',
            f'Участников <:leyla_dnd:980318029860704317>: **{len(list(filter(lambda x: x.status == discord.Status.dnd, guild.members)))}**',
            f'Участников <:leyla_idle:980318419859685457>: **{len(list(filter(lambda x: x.status == discord.Status.idle, guild.members)))}**',
            f'Участников <:leyla_offline:980318029877502003>: **{len(list(filter(lambda x: x.status == discord.Status.offline, guild.members)))}**',
        )
        dates = (
            f'Дата создания сервера: <t:{round(guild.created_at.timestamp())}:R>',
            f'Самый старый канал: {guild.get_channel(channel_ids[0]).mention} | <t:{round(guild.get_channel(channel_ids[0]).created_at.timestamp())}:R>',
            f'Самый молодой канал: {guild.get_channel(channel_ids[-1]).mention} | <t:{round(guild.get_channel(channel_ids[-1]).created_at.timestamp())}:R>',
            f'Самая старая роль: {guild.get_role(role_ids[0]).mention} | <t:{round(guild.get_role(role_ids[0]).created_at.timestamp())}:R>',
            f'Самая молодая роль: {guild.get_role(role_ids[-1]).mention} | <t:{round(guild.get_role(role_ids[-1]).created_at.timestamp())}:R>',
            f'Самый старый участник: {guild.get_member(member_ids[0]).mention} | <t:{round(guild.get_member(member_ids[0]).created_at.timestamp())}:R>',
            f'Самый молодой участник: {guild.get_member(member_ids[-1]).mention} | <t:{round(guild.get_member(member_ids[-1]).created_at.timestamp())}:R>',
            f'Первый зашедший участник: {"".join(first_joined)}',
            f'Последний зашедший участник: {"".join(last_joined)}'
        )
        boosts = (
            f'Включен ли прогресс бустов: **{"Да" if guild.premium_progress_bar_enabled else "Нет"}**',
            f'Бустеров: **{len(guild.premium_subscribers)}**',
            f'Уровень буста: **{guild.premium_tier}**'
        )
        channels = (
            f'Всего каналов: **{len(guild.channels)}**',
            f'Голосовых: **{len(guild.voice_channels)}**',
            f'Текстовых: **{len(guild.text_channels)}**',
            f'Веток: **{len(guild.threads)}**',
            f'Канал правил: {guild.rules_channel.mention if guild.rules_channel else "Отсутствует"}',
            f'Системный канал (чат, куда приходят о том, что кто-то зашёл, бустах и пр.): {guild.system_channel.mention if guild.system_channel else "Отсутствует"}',
        )
        other = (
            f'Стикеров: **{len(guild.stickers)}**',
            f'Эмодзи: **{len(guild.emojis)}**',
            f'Сплэш: Отсутствует' if not guild.splash else f'Сплэш: [ссылка здесь]({guild.splash})',
            f'Владелец: {guild.owner.name}',
            f'Максимальное количество участников: **{guild.max_members}**',
            f'Айди шарда: **{guild.shard_id}**',
        )
        roles = (
            f'Количество ролей: **{len(guild.roles)}**',
            f'Ваша высшая роль: {inter.user.top_role.mention if inter.user in guild.members else "Вам нет на этом сервере("}',
            f'Роль бустеров: {guild.premium_subscriber_role.mention if bool(guild.premium_subscriber_role) else "На сервере нет роли бустеров"}',
        )

        fields = [
            {'name': '> Участники', 'value': '\n'.join(members)},
            {'name': '> Даты', 'value': '\n'.join(dates)},
            {'name': '> Бусты', 'value': '\n'.join(boosts)},
            {'name': '> Каналы', 'value': '\n'.join(channels)},
            {'name': '> Роли', 'value': '\n'.join(roles)},
            {'name': '> Прочее', 'value': '\n'.join(other)},
        ]
        embed = await inter.client.embeds.simple(
            title=f'Информация о {guild.name}',
            description='У сервера нет описания :(' if not guild.description else guild.description,
            fields=fields,
        )

        if guild.icon:
            embed.set_thumbnail(url=guild.icon.url)

        if guild.banner:
            embed.set_image(url=guild.banner.url)

        await send(inter, embed=embed)

    @app_commands.command(
        description="Вывод информации о юзере"
    )
    async def user(self, inter: discord.Interaction, user: Optional[discord.User] = None):
        user = user or inter.user
        statuses = {
            discord.Status.online: '<:leyla_online:980318029764251679>',
            discord.Status.dnd: '<:leyla_dnd:980318029860704317>',
            discord.Status.idle: '<:leyla_idle:980318419859685457>',
            discord.Status.offline: '<:leyla_offline:980318029877502003>'
        }
        embed = await inter.client.embeds.simple(title=f'Информация о {"боте" if user.bot else "пользователе"} {user.name}')
        user = await inter.client.fetch_user(user.id)

        if user.banner:
            embed.set_image(url=user.banner.url)

        embed.set_thumbnail(url=user.display_avatar.url)
        embed.set_footer(text=f"ID: {user.id}")

        main_information = [
            f"Зарегистрировался: **<t:{round(user.created_at.timestamp())}:R>** | {(datetime.utcnow() - user.created_at.replace(tzinfo=None)).days} дней",
            f"Полный никнейм: **{updated_username(user)}**",
        ]

        embeds = [embed]

        if user in inter.guild.members:
            user_to_member = inter.guild.get_member(user.id)
            bool_to_symbol = {True: '+', False: '-'}

            embed.title = f'Информация о {"боте" if user.bot else "пользователе"} {user.name} {"📱" if user_to_member.is_on_mobile() else "🖥️"}'

            permissions_embed = inter.client.embed(
                title=f'Права {user_to_member}',
                description='```' + 'diff\n' + '\n'.join([f'{bool_to_symbol[i[-1]]} {i[0].replace("_", " ").capitalize()}' for i in user_to_member.guild_permissions]) + '```'
            ).start()
            embeds.append(permissions_embed)

            spotify = list(filter(lambda x: isinstance(x, discord.Spotify), user_to_member.activities))
            second_information = [
                f"Зашёл(-ла) на сервер: **<t:{round(user_to_member.joined_at.timestamp())}:R> | {(datetime.utcnow() - user_to_member.joined_at.replace(tzinfo=None)).days} дней**",
                f"Количество ролей: **{len(list(filter(lambda role: role, user_to_member.roles)))}**",
                f"Статус: {statuses[user_to_member.status]}"
            ]

            if len(spotify):
                data = spotify[0]
                timestamps = (str(data._timestamps['end'])[:10], str(data._timestamps['start'])[:10])

                embed.add_field(
                    name="Информация про трек спотифай",
                    value=f"Песня: [{data.title} | {', '.join(data.artists)}]({data.track_url})\n" \
                        f"Альбом: [{data.album}]({data.album_cover_url})\n" \
                        f"Длительность песни: {naturaldelta(data.duration.total_seconds())} | <t:{timestamps[0]}:R> - <t:{timestamps[-1]}:R>"
                )

            if len(user_to_member.activities) > 0:
                activities_embed = inter.client.embed(
                    title=f"Активности {user_to_member}",
                    description='\n'.join([f'{i.name} | <t:{round(i.created_at.timestamp())}:R>' for i in user_to_member.activities])
                ).start()
                embeds.append(activities_embed)

        embed.description = "\n".join(main_information) + "\n" + "\n".join(second_information) if user in inter.guild.members else "\n".join(main_information)

        if len(embeds) > 1:
            view = Paginator(embeds, inter.user)
        else:
            view = None

        await send(inter, embed=embeds[0], view=view) if view is not None else await send(inter, embed=embeds[0])


    @app_commands.command(
        description="Получить эмодзик"
    )
    async def emoji(self, inter: discord.Interaction, emoji: str):
        if emoji in emj.UNICODE_EMOJI_ALIAS_ENGLISH:
            await send(inter, emoji)
        else:
            get_emoji_id = int(''.join(re.findall(r'[0-9]', emoji)))
            url = f"https://cdn.discordapp.com/emojis/{get_emoji_id}.gif?size=480&quality=lossless"
            embed = await inter.client.embeds.simple(
                title=f"Эмодзи **{emoji}**",
                image=await emoji_converter('webp', url)
            )

            await send(inter, embed=embed)

    @app_commands.command(description="Данная команда может поднять сервер или бота в топе на boticord'e")
    @app_commands.describe(up_object="Идентификатор сервера или бота, которого вы хотите апнуть")
    async def up(
        self,
        interaction: discord.Interaction,
        up_object: Optional[str] = None
    ):
        up_object = up_object or str(interaction.guild.id)
        boticord_token = environ['BCORD']
        boticord_api_url = "https://api.boticord.top/v3"
        captcha_prepare_route = "/resources/ups/service/prepare"
        captcha_proceed_route = "/resources/ups/service/proceed"
        captcha_prepare_data = {
            "token": boticord_token,
            "resource": up_object,
            "user": str(interaction.user.id)
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(boticord_api_url + captcha_prepare_route, json=captcha_prepare_data) as response:
                prepare_data_response_json, prepare_data_status = (await response.json(), response.status)

        if prepare_data_status == 429:
            await send(interaction, "Вы уже апали (а если сервер - кто-то уже апнул)! "
                                  f"Приходите через <t:{round(datetime.now().timestamp() + (prepare_data_response_json['result']['cd'] / 1000))}:R>",
                                  ephemeral=True)
            return

        if 'errors' in prepare_data_response_json:
            error_codes = [i['code'] for i in prepare_data_response_json["errors"]]
            error_messages = [i['message'] for i in prepare_data_response_json["errors"]]

            if error_messages[0] == "Unknown user":
                await send(interaction, "Авторизуйтесь на [сайте](<https://boticord.top>), чтобы апнуть")
                return

            errors = zip(error_codes, error_messages)
            await send(interaction,
                f"Такого сервера или бота не существует (или ещё какая-то ошибка).\n" +
                '\n'.join([f'{error_code} - {error_message}' for error_code, error_message in errors]),
                ephemeral=True
            )
            return

        prepare_captcha = prepare_data_response_json["result"]["captcha"]
        captcha_id = prepare_captcha["id"]
        emojis = zip(prepare_captcha["choices"], list(range(3)))
        image = prepare_captcha['image']
        await interaction.response.send_message(
            file=discord.File(
                BytesIO(base64.b64decode(image)),
                filename="captcha.jpg"
            )
        )
        message = await interaction.original_response()
        reactions = {emoji: index for emoji, index in emojis}

        for emoji in reactions.keys():
            await message.add_reaction(emoji)

        await asyncio.sleep(0.5)
        try:
            reaction = (await interaction.client.wait_for('reaction_add', timeout=15))[0]
        except asyncio.TimeoutError:
            await send(interaction, "Никто не прошёл капчу! Время вышло.")
            return
        finally:
            captcha_answer = reactions[reaction.emoji]
            proceed_to_send_data = {
                "token": boticord_token,
                "resource": str(up_object),
                "user": str(interaction.user.id),
                "captchaId": captcha_id,
                "captchaAnswer": captcha_answer
            }
            async with aiohttp.ClientSession() as session:
                async with session.post(boticord_api_url + captcha_proceed_route, json=proceed_to_send_data) as response:
                    proceed_data_response = await response.json()

            if 'errors' in proceed_data_response:
                await send(interaction, "Вы выбрали неверный эмодзи.")
            else:
                await message.clear_reactions()
                await interaction.edit_original_response(content="[UP](<https://boticord.top>) был успешно произведён! ✅", attachments=[])

    @app_commands.command(name='emoji-random', description="Я найду тебе рандомный эмодзик :3")
    @is_nsfw()
    async def random_emoji(self, inter: discord.Interaction):
        emoji = random.choice(inter.client.emojis)
        await send(inter, embed=await inter.client.embeds.simple(description="Эмодзяяяяяяяя", image=emoji.url, fields=[
            {'name': 'Скачать эмодзик', 'value': f'[ТЫКТЫКТЫК]({emoji.url})'}]))

    @app_commands.command(
        name="random-anime",
        description="Вы же любите аниме? Я да, а вот тут я могу порекомендовать вам аниме!"
    )
    @app_commands.guilds(864367089102749726)
    async def random_anime(self, inter: discord.Interaction):
        url = 'https://animego.org'

        async with aiohttp.ClientSession(
                headers={
                    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
                    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/94.0.4606.81 Safari/537.36 OPR/80.0.4170.91',
                    'cookie': environ['COOKIE']
                }) as session:
            async with session.get(f'{url}/anime/random') as res:
                soup = BeautifulSoup(await res.text(), 'html.parser')
                name = soup.select('.anime-title')[0].find('h1', class_=False).text
                img = soup.find('div', class_='anime-poster').find('img', class_=False).get('src')
                desc = soup.find('div', class_='description').text
                url = f'{url}{res.url._val.path}'
                await session.close()
        desc = re.sub('\n', '', desc, 1)
        await send(inter,
            embed=await inter.client.embeds.simple(
                description=f'**[{name}]({url})**\n**Описание**\n> {desc}',
                thumbnail=re.sub('media/cache/thumbs_\d{3}x\d{3}', '', img)
            )
        )

    @app_commands.command(name="currency", description="Подскажу вам курс той или иной валюты :) (В рублях!)")
    async def currency_converter(self, inter: discord.Interaction, currency: str, how_many: float = 0.0):
        async with inter.client.session.get('https://www.cbr-xml-daily.ru/daily_json.js') as response:
            cb_data = await response.text()

        json_cb_data = json.loads(cb_data)
        get_currency = {i: j['Name'] for i, j in json_cb_data['Valute'].items()}
        data = json_cb_data["Valute"]
        view = CurrencyButton()

        if currency.upper() in data:
            upper_currency = currency.upper()

            await send(inter,
                embed=await inter.client.embeds.simple(
                    title=f'Курс - {get_currency[upper_currency]} ({upper_currency})',
                    description=f'Один {get_currency[upper_currency]} на данный момент стоит **{round(data[upper_currency]["Value"], 2) / data[upper_currency]["Nominal"]}** рублей. ({round(data[upper_currency]["Value"] - data[upper_currency]["Previous"], 1)})',
                    fields=[
                        {
                            "name": "Абсолютная погрешность",
                            "value": abs(data[upper_currency]["Value"] - round(data[upper_currency]["Value"])),
                            'inline': True
                        },
                        {
                            "name": "Прошлая стоимость",
                            "value": data[upper_currency]['Previous'] / data[upper_currency]['Nominal'],
                            'inline': True
                        }, None if how_many == 0 else {
                            "name": f"Сколько **{how_many} {upper_currency}** в рублях",
                            "value": round(how_many * (data[upper_currency]['Value'] / data[upper_currency]['Nominal']),
                                           2),
                        },
                    ],
                    footer={"text": 'Вся информация взята с официального API ЦБ РФ.',
                            'icon_url': 'https://cdn.discordapp.com/attachments/894108349367484446/951452412714045460/unknown.png?width=493&height=491'}
                ), view=view
            )
        else:
            await send(inter,
                embed=await inter.client.embeds.simple(
                    title='Курс... Так, стоп',
                    description="Такой валюты не существует! Попробуйте выбрать любую из валют (Кнопка ниже)"
                ), view=view
            )

    @app_commands.command(description="Переведу тебе всё, что можно!")
    async def translate(self, inter: discord.Interaction, text: str, to_language: str, from_language: str = 'auto'):
        google = GoogleTranslator()
        data = await google.translate_async(text, to_language, from_language)

        await send(inter,
            embed=await inter.client.embeds.simple(
                title='Лейла-переводчик',
                description=data,
                fields=[{"name": "Оригинальный текст", "value": text}],
                footer={
                    "text": f'Переводено с {from_language} на {to_language}',
                    'icon_url': 'https://upload.wikimedia.org/wikipedia/commons/thumb/d/d7/Google_Translate_logo.svg/1200px-Google_Translate_logo.svg.png'
                }
            )
        )

    @app_commands.command(description="Помогу решить почти любой пример!")
    async def calculator(self, inter: discord.Interaction, expression: str):
        async with inter.client.session.get(f'http://api.mathjs.org/v4/?expr={quote(expression)}') as response:
            data = await response.text()

        await send(inter,
            embed=await inter.client.embeds.simple(
                title='Калькулятор',
                fields=[{"name": "Введённый пример", "value": expression, 'inline': True},
                        {'name': "Результат", "value": data, 'inline': True}]
            )
        )

    @boticord_info_cmd.command(name='server', description="Вывод информации о сервере с BotiCord'a!")
    async def boticord_server_info(self, inter: discord.Interaction, guild: Optional[str] = None):
        async with inter.client.session.get(
                f'https://api.boticord.top/v1/server/{inter.client.get_guild(guild).id if inter.client.get_guild(guild) in inter.client.guilds else inter.guild.id if guild is None else guild}') as response:
            request = await response.json()

        if 'information' in request.keys():
            links_array = [
                f"Инвайт: {request['information']['links']['invite']}" if request['information']['links'][
                    'invite'] else None,
                f"Твич: {request['information']['links']['twitch']}" if request['information']['links'][
                    'twitch'] else None,
                f"Стим: {request['information']['links']['steam']}" if request['information']['links'][
                    'steam'] else None,
                f"ВК: {request['information']['links']['vk']}" if request['information']['links']['vk'] else None,
                f"Сайт: {request['information']['links']['site']}" if request['information']['links']['site'] else None,
                f"Ютуб: {request['information']['links']['youtube']}" if request['information']['links'][
                    'youtube'] else None,
            ]
            md = cld.monthrange(datetime.now().year, datetime.now().month)[-1]
            embed = await inter.client.embeds.simple(
                title=request['information']['name'],
                description=f'**Владелец:** {guild.owner.name if guild else inter.guild.owner.name}\n' +
                            BeautifulSoup(request['information']['longDescription'], 'lxml').text if guild in inter.client.guilds else '' + BeautifulSoup(request[
                    'information']['longDescription']).text,
                url=f"https://boticord.top/server/{inter.client.get_guild(guild).id if inter.client.get_guild(guild) in inter.client.guilds else inter.guild.id if guild is None else guild}",
                footer={"text": request['information']['shortDescription'],
                        'icon_url': inter.user.display_avatar.url},
                fields=[
                    {
                        "name": f"Количество бампов (оценок) | До сброса (дней)",
                        "value": str(request['information']['bumps']) + " | " + str(md - datetime.now().day),
                        "inline": True
                    },
                    {
                        "name": "Количество участников",
                        "value": request['information']['members'][0],
                        "inline": True
                    },
                    {
                        "name": "Тэги",
                        "value": ', '.join(request['information']['tags']) if len(
                            request['information']['tags']) > 0 else "У этого сервера нет тэгов.",
                        "inline": True
                    },
                    {
                        "name": "Прочие ссылки",
                        "value": "\n".join([i for i in links_array if not i is None]),
                        "inline": True
                    }
                ],
            )

            if request['shortCode']:
                embed.add_field(name="Короткая ссылка", value=f'https://bcord.cc/s/{request["shortCode"]}', inline=True)

            if request['information']['avatar']:
                embed.set_thumbnail(url=request['information']['avatar'])
        else:
            raise CustomError("Сервера нет на ботикорд (или произошла какая-либо непредвиденная ошибка).")

        await send(inter, embed=embed)

    @boticord_info_cmd.command(name='bot', description="Вывод информации о боте с BotiCord'a!")
    async def boticord_bot_info(self, inter: discord.Interaction, bot: Optional[str] = None):
        async with inter.client.session.get(f'https://api.boticord.top/v1/bot/{bot}') as response:
            request = await response.json()

        if 'information' in request:
            fetch_developers = [await inter.client.fetch_user(i) for i in request["information"]["developers"]]
            fields = [
                {
                    "name": "Статистика", "value": f'Серверов: {request["information"]["stats"]["servers"]}\n' + \
                                                   f'Пользователей: {request["information"]["stats"]["users"]}\n' + \
                                                   f'Шардов: {request["information"]["stats"]["shards"]}\n', "inline": True
                },
                {"name": "Тэги", "value": ', '.join(request['information']['tags']), "inline": True},
                {
                    "name": "BCord статистика", "value": f'Оценок: {request["information"]["bumps"]}\n' + \
                                                         f'Добавлен раз: {request["information"]["added"]}\n' + \
                                                         f'Префикс: {request["information"]["prefix"]}\n', "inline": True
                },
                {"name": "Разработчики", "value": f'Разработчики: {", ".join([str(i) for i in fetch_developers])}\n', "inline": True}
            ]

            embed = await inter.client.embeds.simple(
                title=f'Информация о {bot}',
                description=BeautifulSoup(request['information']['longDescription'], 'lxml').text,
                footer={'text': request['information']['shortDescription'], 'icon_url': inter.user.display_avatar.url},
                fields=fields
            )
            await send(inter, embed=embed)
        else:
            raise CustomError("Я не нашла ничего по такому запросу!")

    async def giveaway_check(self, interaction, time):
        await asyncio.sleep(time)

        async for i in interaction.client.config.DB.giveaway.find({"time": {"$lte": datetime.now()}}):
            if interaction.client.get_guild(i['guild']) in interaction.client.guilds:
                message = await interaction.client.get_channel(i['channel']).fetch_message(i['message_id'])
                embed = await interaction.client.embeds.simple(
                    title='> Розыгрыш окончен!',
                    description=f"**Приз:** {i['prize']}\n**Победитель:** {''.join(random.choices([i.mention async for i in message.reactions[0].users()], k=i['count']))}",
                )
                await message.edit(embed=embed)

            await interaction.client.config.DB.giveaway.delete_one({"guild": i['guild'], 'prize': i['prize']})


    @app_commands.command(name="giveaway", description="Можно всякие там розыгрыши делатц...")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def utilities_giveaway(
        self, inter: discord.Interaction,
        giveaway_channel: discord.TextChannel, prize: str,
        time: int, unit: Literal['Секунд', 'Минут', 'Часов', 'Дней'], prizes_count: int = 1
    ):
        if time <= 0:
            raise CustomError("Э! Ниже нуля нельзя! Время укажите, пожалуйста, корректное \🥺")
        else:
            time_convert = {
                'Секунд': datetime.now() + timedelta(seconds=time),
                'Минут': datetime.now() + timedelta(minutes=time),
                'Часов': datetime.now() + timedelta(hours=time),
                'Дней': datetime.now() + timedelta(days=time),
            }

            embed = await inter.client.embeds.simple(
                title='> Розыгрыш!',
                description=f"**Приз:** {prize}",
                footer={"text": f'До окончания: {time} {unit.lower()}', 'icon_url': inter.user.display_avatar.url}
            )
            message = await giveaway_channel.send(embed=embed)
            await message.add_reaction('👍')
            await inter.client.config.DB.giveaway.insert_one(
                {"guild": inter.guild.id, "count": prizes_count, "prize": prize, "time": time_convert[unit],
                 "channel": giveaway_channel.id,
                 "message_id": message.id}
            )
            asyncio.create_task(self.giveaway_check(inter, time_convert[unit]))

    @app_commands.command(name='role-info', description="Выдам информацию о любой роли на сервере")
    async def utilities_role_info(self, inter: discord.Interaction, role: discord.Role):
        role_info_array = [
            f'Цвет роли: **{hex(role.color.value)}**',
            f'Интеграция: **{"Да" if role.is_integration() else "Нет"}**',
            f'Участников на этой роли: **{len(role.members)}**',
            f'ID роли: **{role.id}**',
            f'Упоминание роли: {role.mention}',
            f'Позиция: **{role.position}**',
            f'Роль создана: <t:{round(role.created_at.timestamp())}:D>'
        ]
        embed = await inter.client.embeds.simple(
            title=f"Информация о {role.name}",
            description='\n'.join(role_info_array),
        )

        if role.icon:
            embed.set_thumbnail(url=role.icon.url)

        await send(inter, embed=embed)

    @app_commands.command(
        name='wikipedia',
        description="Найдётся всё!"
    )
    async def utilities_wiki(self, inter: discord.Interaction, query: str):
        wikipedia.set_lang(prefix='ru')
        wiki_view = discord.ui.View()

        if len(wikipedia.search(query)):
            wiki_view.add_item(
                WikiDropdown(
                    wiki_options=[SelectOption(label=i) for i in wikipedia.search(query)],
                    author=inter.user
                )
            )
        else:
            wiki_view.add_item(discord.ui.Button(label='Ничего не найдено :(', disabled=True))

        await send(inter, view=wiki_view)


    async def reminder_task(self, inter):
        await asyncio.sleep(1)
        db = inter.client.config.DB.reminder
        reminders = db.find({'time': {'$lte': datetime.now()}})

        async for reminder in reminders:
            ids = reminder['member']
            member = await inter.client.fetch_user(ids)
            #channel = await inter.client.fetch_channel(reminder['channel'])
            embed = await inter.client.embeds.simple(
                title='Вы ничего не забыли?',
                description='Вы просили меня, напомнить Вас о чём-то важном, наверное',
                fields=[{'name': 'Напоминание', 'value': reminder['text'] if len(reminder['text']) < 1024 else reminder['text'][:1023]+'...'}]
            )

            await send(inter, content=inter.user.mention, embed=embed)
            return await db.delete_one(reminder)

    @utilities_reminder.command(
        name="set",
        description='Установка напоминания',
    )
    async def reminder_set(self, inter: discord.Interaction, text: str, duration: int, unit: Literal['Секунд', 'Минут', 'Часов', 'Дней']):
        time_convert = {
            'Секунд': datetime.now() + timedelta(seconds=duration),
            'Минут': datetime.now() + timedelta(minutes=duration),
            'Часов': datetime.now() + timedelta(hours=duration),
            'Дней': datetime.now() + timedelta(days=duration)
        }
        db = inter.client.config.DB.reminder

        if not re.match(r'https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)', text):
            if duration <= 0:
                raise CustomError("Э! Ниже нуля нельзя! Продолжительность укажите, пожалуйста, корректную \🥺")
            else:
                await db.insert_one({"guild": inter.guild.id, "member": inter.user.id, "text": text, 'time': time_convert[unit], 'channel': inter.channel.id})
                await send(inter,
                    embed=await inter.client.embeds.simple(
                        title="Напоминалка установлена!",
                        fields=[
                            {'name': 'Сообщение', 'value': text[:1023]},
                            {'name': 'Время', 'value': f'{duration} {unit.lower()}'}
                        ]
                    )
                )
                await asyncio.create_task(self.reminder_task(inter))
        else:
            await send(inter, 'Нельзя добавлять ссылки, увы :(')

    @app_commands.command(
        name="invites",
        description="Показывает топ приглашений"
    )
    async def invites_top_info(self, inter: discord.Interaction):
        data = enumerate(sorted([(i.uses, str(i.inviter), i.url) for i in await inter.guild.invites()], key=lambda x: x[0], reverse=True))
        invite_data = list(data)
        yield_invite_data = lambda _: (f'{i[0]+1}. "{i[-1][-1].split("/")[-1]}" -> {i[1][0]} | {i[1][1]}' for i in invite_data if i[0]+1 <= 15)

        await send(inter,
            embed=inter.client.embed(
                title="Топ тех, кто приглашал",
                description='```py\n' + '\n'.join(list(yield_invite_data(invite_data))) + '```'
            ).start()
        )


async def setup(bot: commands.Bot):
    await bot.add_cog(Utilities(bot))
