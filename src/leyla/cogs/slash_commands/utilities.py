import asyncio
import base64
import calendar as cld
import json
import random
import re
from datetime import datetime, timedelta, timezone
from io import BytesIO
from os import environ
from typing import TYPE_CHECKING, Any, Literal, cast
from urllib.parse import quote

import aiohttp
import discord
import emoji as emj
import textwrap3
import wikipedia
from bs4 import BeautifulSoup, Tag
from discord import SelectOption, app_commands
from discord.ext import commands
from google.translator import GoogleTranslator
from humanize import naturaldelta

from leyla.tools.buttons import CurrencyButton
from leyla.tools.decoders import Decoder
from leyla.tools.exceptions import CustomError, is_nsfw
from leyla.tools.interactions import send
from leyla.tools.links import emoji_converter
from leyla.tools.paginator import Paginator
from leyla.tools.ui import message as ui_message
from leyla.tools.update_changer import updated_username

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

# Нетипизированные библиотеки — доступ через Any-алиасы (паттерн из Tools/blurplefier)
wiki: Any = wikipedia
tw3: Any = textwrap3


class WikiDropdown(discord.ui.Select[Any]):
    def __init__(self, author: discord.abc.User, wiki_options: list[SelectOption]) -> None:
        self.author = author

        options = wiki_options
        super().__init__(
            placeholder="Выберите статью",
            min_values=1,
            max_values=1,
            options=options,
            custom_id="wiki_dropdown"
        )

    async def callback(self, interaction: discord.Interaction[Any]) -> None:
        await interaction.response.defer()

        if interaction.user.id == self.author.id:
            bot = cast("Leyla", interaction.client)
            data = wiki.page(title=wiki.search(self.values[0])[0])
            embeds = [await bot.embeds.simple(title=data.title, url=data.url, description=i) for i in tw3.wrap(data.content, 1998)]
            await interaction.edit_original_response(view=Paginator(embeds, interaction.user).build())
        else:
            await send(interaction, 'Не ты вызывал команду!', ephemeral=True)


class Utilities(commands.Cog, name="слэш-утилиты", description="Вроде некоторые команды полезны, хд."):

    COG_EMOJI = "🔧"

    boticord_info_cmd = app_commands.Group(name="bcinfo", description="Вывод информации о сервере с BotiCord")
    utilities_reminder = app_commands.Group(name="reminder", description='Напоминалка')

    def __init__(self, bot: Any) -> None:
        self.bot = bot
        # фоновые задачи (ссылки держим, чтобы их не собрал GC — RUF006)
        self._background_tasks: set[asyncio.Task[None]] = set()

    @app_commands.command(
        description="Вывод аватара участника"
    )
    async def avatar(self, inter: discord.Interaction[Any], user: discord.User | None = None) -> None:
        user = user or cast("discord.User", inter.user)
        bot = cast("Leyla", inter.client)
        formats = [
            f"[PNG]({user.display_avatar.replace(format='png', size=1024).url}) | ",
            f"[JPG]({user.display_avatar.replace(format='jpg', size=1024).url})",
            f" | [GIF]({user.display_avatar.replace(format='gif', size=1024).url})" if user.display_avatar.is_animated() else ""
        ]
        embed = await bot.embeds.simple(
            title=f"Аватар {'бота' if user.bot else 'пользователя'} {user.name}",
            description=''.join(formats),
            image=user.display_avatar.url
        )
        await send(inter, view=embed)

    @app_commands.command(
        description='Перевод в/из азбуки морзе.'
    )
    async def crypter(self, inter: discord.Interaction[Any], decoder: Literal['Морзе', 'Шифр Цезаря'],
                      variant: Literal['crypt', 'decrypt'], text: str) -> None:
        bot = cast("Leyla", inter.client)
        if decoder == "Морзе":
            if variant == 'crypt':
                morse = Decoder().to_morse(text)
            elif variant == 'decrypt':
                morse = Decoder().from_morse(text)

            embed = await bot.embeds.simple(
                title='Decoder/Encoder морзе.',
                description=morse
            )

        elif decoder == "Шифр Цезаря":
            if variant == 'crypt':
                cezar = ''.join([chr(ord(i) + 3) for i in text])

            elif variant == 'decrypt':
                cezar = ''.join([chr(ord(i) - 3) for i in text])

            embed = await bot.embeds.simple(
                title='Decoder/Encoder шифра Цезаря (3).',
                description=' '.join([i for i in cezar.split()])
            )

        await send(inter, view=embed)

    @app_commands.command(
        description="Вывод информации о гильдии",
    )
    @app_commands.describe(guild="ID или название сервера (по умолчанию — текущий)")
    async def guild(self, inter: discord.Interaction[Any], guild: str | None = None) -> None:
        # В discord.py нет типа параметра Guild для слэш-команд — ищем сервер сами
        if guild is None:
            if inter.guild is None:
                return
            target = inter.guild
        else:
            query = guild
            target = inter.client.get_guild(int(query)) if query.isdigit() else discord.utils.get(inter.client.guilds, name=query)

            if target is None:
                raise commands.GuildNotFound(query)

        channel_ids = sorted(list(i.id for i in target.channels if not isinstance(i, discord.CategoryChannel)))
        role_ids = sorted(list(i.id for i in target.roles if i.id != target.default_role.id and not i.is_integration()))
        member_ids = sorted(list(i.id for i in target.members if not i.bot))
        join_dates = sorted(
            member.joined_at
            for member in target.members
            if member.id != target.owner_id and isinstance(member.joined_at, datetime)
        )
        last_joined = list(i.mention + ' | ' + f'<t:{round(i.joined_at.timestamp())}:R>' for i in target.members if i.joined_at is not None and i.joined_at == join_dates[-1])
        first_joined = list(i.mention + ' | ' + f'<t:{round(i.joined_at.timestamp())}:R>' for i in target.members if i.joined_at is not None and i.joined_at == join_dates[0])  # Колбаски ^--------------^

        members = (
            f'Ботов: **{len(list(i.id for i in target.members if i.bot))}**',
            f'Участников (не считая ботов): **{len(list(i.id for i in target.members if not i.bot))}**',
            f'Участников <:leyla_online:980318029764251679> (считая ботов): **{len([i for i in target.members if i.status == discord.Status.online])}**',
            f'Участников <:leyla_dnd:980318029860704317>: **{len([i for i in target.members if i.status == discord.Status.dnd])}**',
            f'Участников <:leyla_idle:980318419859685457>: **{len([i for i in target.members if i.status == discord.Status.idle])}**',
            f'Участников <:leyla_offline:980318029877502003>: **{len([i for i in target.members if i.status == discord.Status.offline])}**',
        )
        # айдишники взяты из собственных списков гильдии — каналы/роли/участники точно есть в кэше
        oldest_channel = cast("discord.abc.GuildChannel", target.get_channel(channel_ids[0]))
        newest_channel = cast("discord.abc.GuildChannel", target.get_channel(channel_ids[-1]))
        oldest_role = cast("discord.Role", target.get_role(role_ids[0]))
        newest_role = cast("discord.Role", target.get_role(role_ids[-1]))
        oldest_member = cast("discord.Member", target.get_member(member_ids[0]))
        newest_member = cast("discord.Member", target.get_member(member_ids[-1]))
        dates = (
            f'Дата создания сервера: <t:{round(target.created_at.timestamp())}:R>',
            f'Самый старый канал: {oldest_channel.mention} | <t:{round(oldest_channel.created_at.timestamp())}:R>',
            f'Самый молодой канал: {newest_channel.mention} | <t:{round(newest_channel.created_at.timestamp())}:R>',
            f'Самая старая роль: {oldest_role.mention} | <t:{round(oldest_role.created_at.timestamp())}:R>',
            f'Самая молодая роль: {newest_role.mention} | <t:{round(newest_role.created_at.timestamp())}:R>',
            f'Самый старый участник: {oldest_member.mention} | <t:{round(oldest_member.created_at.timestamp())}:R>',
            f'Самый молодой участник: {newest_member.mention} | <t:{round(newest_member.created_at.timestamp())}:R>',
            f'Первый зашедший участник: {"".join(first_joined)}',
            f'Последний зашедший участник: {"".join(last_joined)}'
        )
        boosts = (
            f'Включен ли прогресс бустов: **{"Да" if target.premium_progress_bar_enabled else "Нет"}**',
            f'Бустеров: **{len(target.premium_subscribers)}**',
            f'Уровень буста: **{target.premium_tier}**'
        )
        channels = (
            f'Всего каналов: **{len(target.channels)}**',
            f'Голосовых: **{len(target.voice_channels)}**',
            f'Текстовых: **{len(target.text_channels)}**',
            f'Веток: **{len(target.threads)}**',
            f'Канал правил: {target.rules_channel.mention if target.rules_channel else "Отсутствует"}',
            f'Системный канал (чат, куда приходят о том, что кто-то зашёл, бустах и пр.): {target.system_channel.mention if target.system_channel else "Отсутствует"}',
        )
        owner = cast("discord.Member", target.owner)
        other = (
            f'Стикеров: **{len(target.stickers)}**',
            f'Эмодзи: **{len(target.emojis)}**',
            'Сплэш: Отсутствует' if not target.splash else f'Сплэш: [ссылка здесь]({target.splash})',
            f'Владелец: {owner.name}',
            f'Максимальное количество участников: **{target.max_members}**',
            f'Айди шарда: **{target.shard_id}**',
        )
        your_role = (
            inter.user.top_role.mention
            if isinstance(inter.user, discord.Member) and inter.user in target.members
            else "Вам нет на этом сервере("
        )
        roles = (
            f'Количество ролей: **{len(target.roles)}**',
            f'Ваша высшая роль: {your_role}',
            f'Роль бустеров: {target.premium_subscriber_role.mention if target.premium_subscriber_role is not None else "На сервере нет роли бустеров"}',
        )

        fields = [
            {'name': '> Участники', 'value': '\n'.join(members)},
            {'name': '> Даты', 'value': '\n'.join(dates)},
            {'name': '> Бусты', 'value': '\n'.join(boosts)},
            {'name': '> Каналы', 'value': '\n'.join(channels)},
            {'name': '> Роли', 'value': '\n'.join(roles)},
            {'name': '> Прочее', 'value': '\n'.join(other)},
        ]
        bot = cast("Leyla", inter.client)
        embed = await bot.embeds.simple(
            title=f'Информация о {target.name}',
            description='У сервера нет описания :(' if not target.description else target.description,
            fields=fields,
            thumbnail=target.icon.url if target.icon else None,
            image=target.banner.url if target.banner else None,
        )

        await send(inter, view=embed)

    @app_commands.command(
        description="Вывод информации о юзере"
    )
    async def user(self, inter: discord.Interaction[Any], user: discord.User | None = None) -> None:
        user = user or cast("discord.User", inter.user)
        bot = cast("Leyla", inter.client)
        statuses = {
            discord.Status.online: '<:leyla_online:980318029764251679>',
            discord.Status.dnd: '<:leyla_dnd:980318029860704317>',
            discord.Status.idle: '<:leyla_idle:980318419859685457>',
            discord.Status.offline: '<:leyla_offline:980318029877502003>'
        }
        title = f'Информация о {"боте" if user.bot else "пользователе"} {user.name}'
        user = await bot.fetch_user(user.id)

        main_information = [
            f"Зарегистрировался: **<t:{round(user.created_at.timestamp())}:R>** | {(datetime.now(timezone.utc) - user.created_at).days} дней",
            f"Полный никнейм: **{updated_username(user)}**",
        ]
        description = '\n'.join(main_information)
        fields: list[Any] = []
        extra_pages: list[discord.ui.LayoutView] = []

        if inter.guild is not None and user in inter.guild.members:
            # участник точно в кэше — проверка `user in members` уже прошла
            user_to_member = cast("discord.Member", inter.guild.get_member(user.id))
            bool_to_symbol = {True: '+', False: '-'}

            title += f' {"📱" if user_to_member.is_on_mobile() else "🖥️"}'

            extra_pages.append(await bot.embeds.simple(
                title=f'Права {user_to_member}',
                description='```' + 'diff\n' + '\n'.join([f'{bool_to_symbol[i[-1]]} {i[0].replace("_", " ").capitalize()}' for i in user_to_member.guild_permissions]) + '```'
            ))

            spotify = [a for a in user_to_member.activities if isinstance(a, discord.Spotify)]
            # у участников из кэша joined_at всегда заполнен
            joined_at = cast("datetime", user_to_member.joined_at)
            second_information = [
                f"Зашёл(-ла) на сервер: **<t:{round(joined_at.timestamp())}:R> | {(datetime.now(timezone.utc) - joined_at).days} дней**",
                f"Количество ролей: **{len([role for role in user_to_member.roles if role])}**",
                f"Статус: {statuses[user_to_member.status]}"
            ]

            if len(spotify):
                data = spotify[0]
                timestamps = (str(data.end)[:10], str(data.start)[:10])

                fields.append({
                    "name": "Информация про трек спотифай",
                    "value": f"Песня: [{data.title} | {', '.join(data.artists)}]({data.track_url})\n" \
                        f"Альбом: [{data.album}]({data.album_cover_url})\n" \
                        f"Длительность песни: {naturaldelta(data.duration.total_seconds())} | <t:{timestamps[0]}:R> - <t:{timestamps[-1]}:R>"
                })

            if len(user_to_member.activities) > 0:
                extra_pages.append(await bot.embeds.simple(
                    title=f"Активности {user_to_member}",
                    description='\n'.join([f'{i.name} | <t:{round(i.created_at.timestamp())}:R>' for i in user_to_member.activities if i.created_at is not None])
                ))

            description = "\n".join(main_information) + "\n" + "\n".join(second_information)

        embed = await bot.embeds.simple(
            title=title,
            description=description,
            fields=fields,
            image=user.banner.url if user.banner else None,
            thumbnail=user.display_avatar.url,
            footer=f"ID: {user.id}",
        )

        pages = [embed, *extra_pages]
        if len(pages) > 1:
            await send(inter, view=Paginator(pages, inter.user).build())
        else:
            await send(inter, view=embed)


    @app_commands.command(
        description="Получить эмодзик"
    )
    async def emoji(self, inter: discord.Interaction[Any], emoji: str) -> None:
        if emoji in emj.UNICODE_EMOJI_ALIAS_ENGLISH:  # pyright: ignore[reportAttributeAccessIssue, reportUnknownMemberType] — emoji 2.16 больше не хранит алиасы, фича мертва
            await send(inter, emoji)
        else:
            get_emoji_id = int(''.join(re.findall(r'[0-9]', emoji)))
            url = f"https://cdn.discordapp.com/emojis/{get_emoji_id}.gif?size=480&quality=lossless"
            bot = cast("Leyla", inter.client)
            embed = await bot.embeds.simple(
                title=f"Эмодзи **{emoji}**",
                image=await emoji_converter('webp', url)
            )

            await send(inter, view=embed)

    @app_commands.command(description="Данная команда может поднять сервер или бота в топе на boticord'e")
    @app_commands.describe(up_object="Идентификатор сервера или бота, которого вы хотите апнуть")
    async def up(
        self,
        interaction: discord.Interaction[Any],
        up_object: str | None = None
    ) -> None:
        if interaction.guild is None:
            return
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

        async with aiohttp.ClientSession() as session, session.post(boticord_api_url + captcha_prepare_route, json=captcha_prepare_data) as response:
            prepare_data_response_json = cast("dict[str, Any]", await response.json())
            prepare_data_status = response.status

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

            errors = zip(error_codes, error_messages, strict=False)
            await send(interaction,
                "Такого сервера или бота не существует (или ещё какая-то ошибка).\n" +
                '\n'.join([f'{error_code} - {error_message}' for error_code, error_message in errors]),
                ephemeral=True
            )
            return

        prepare_captcha = prepare_data_response_json["result"]["captcha"]
        captcha_id = prepare_captcha["id"]
        emojis = zip(prepare_captcha["choices"], list(range(3)), strict=False)
        image = prepare_captcha['image']
        await send(interaction,
            file=discord.File(
                BytesIO(base64.b64decode(image)),
                filename="captcha.jpg"
            )
        )
        message = await interaction.original_response()
        reactions = {emoji: index for emoji, index in emojis}

        for emoji in reactions:
            await message.add_reaction(emoji)

        await asyncio.sleep(0.5)
        try:
            reaction = (await cast("Leyla", interaction.client).wait_for('reaction_add', timeout=15))[0]
        except asyncio.TimeoutError:
            await send(interaction, "Никто не прошёл капчу! Время вышло.")
            return

        # в оригинале этот блок жил в finally и падал на незаписанной reaction при таймауте
        captcha_answer = reactions[reaction.emoji]
        proceed_to_send_data = {
            "token": boticord_token,
            "resource": str(up_object),
            "user": str(interaction.user.id),
            "captchaId": captcha_id,
            "captchaAnswer": captcha_answer
        }
        async with aiohttp.ClientSession() as session, session.post(boticord_api_url + captcha_proceed_route, json=proceed_to_send_data) as response:
            proceed_data_response = cast("dict[str, Any]", await response.json())

        if 'errors' in proceed_data_response:
            await send(interaction, "Вы выбрали неверный эмодзи.")
        else:
            await message.clear_reactions()
            await interaction.edit_original_response(view=ui_message("[UP](<https://boticord.top>) был успешно произведён! ✅"), attachments=[])

    @app_commands.command(name='emoji-random', description="Я найду тебе рандомный эмодзик :3")
    @is_nsfw()
    async def random_emoji(self, inter: discord.Interaction[Any]) -> None:
        bot = cast("Leyla", inter.client)
        emoji = random.choice(bot.emojis)
        await send(inter, view=await bot.embeds.simple(description="Эмодзяяяяяяяя", image=emoji.url, fields=[
            {'name': 'Скачать эмодзик', 'value': f'[ТЫКТЫКТЫК]({emoji.url})'}]))

    @app_commands.command(
        name="random-anime",
        description="Вы же любите аниме? Я да, а вот тут я могу порекомендовать вам аниме!"
    )
    @app_commands.guilds(864367089102749726)
    async def random_anime(self, inter: discord.Interaction[Any]) -> None:
        url = 'https://animego.org'

        async with aiohttp.ClientSession(
                headers={
                    'accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/avimage,image/webp,image/apng,*/*;q=0.8,application/signed-exchange;v=b3;q=0.9',
                    'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/94.0.4606.81 Safari/537.36 OPR/80.4170.91',
                    'cookie': environ['COOKIE']
                }) as session, session.get(f'{url}/anime/random') as res:
            soup = BeautifulSoup(await res.text(), 'html.parser')
            name = cast("Tag", soup.select('.anime-title')[0].find('h1', class_=False)).text
            img = cast("Tag", cast("Tag", soup.find('div', class_='anime-poster')).find('img', class_=False)).get('src')
            desc = cast("Tag", soup.find('div', class_='description')).text
            url = f'{url}{res.url.path}'
            await session.close()
        desc = re.sub('\n', '', desc, count=1)
        thumbnail = re.sub(r'media/cache/thumbs_\d{3}x\d{3}', '', img) if isinstance(img, str) else None
        bot = cast("Leyla", inter.client)
        await send(inter,
            view=await bot.embeds.simple(
                description=f'**[{name}]({url})**\n**Описание**\n> {desc}',
                thumbnail=thumbnail
            )
        )

    @app_commands.command(name="currency", description="Подскажу вам курс той или иной валюты :) (В рублях!)")
    async def currency_converter(self, inter: discord.Interaction[Any], currency: str, how_many: float = 0.0) -> None:
        bot = cast("Leyla", inter.client)
        async with bot.http_session().get('https://www.cbr-xml-daily.ru/daily_json.js') as response:
            cb_data = await response.text()

        json_cb_data = cast("dict[str, Any]", json.loads(cb_data))
        get_currency = {i: j['Name'] for i, j in json_cb_data['Valute'].items()}
        data = json_cb_data["Valute"]
        view = CurrencyButton()

        if currency.upper() in data:
            upper_currency = currency.upper()

            fields: list[dict[str, object]] = [
                {
                    "name": "Абсолютная погрешность",
                    "value": abs(data[upper_currency]["Value"] - round(data[upper_currency]["Value"])),
                    'inline': True
                },
                {
                    "name": "Прошлая стоимость",
                    "value": data[upper_currency]['Previous'] / data[upper_currency]['Nominal'],
                    'inline': True
                },
            ]
            if how_many != 0:
                fields.append({
                    "name": f"Сколько **{how_many} {upper_currency}** в рублях",
                    "value": round(how_many * (data[upper_currency]['Value'] / data[upper_currency]['Nominal']), 2),
                })

            await send(inter,
                view=ui_message(
                    title=f'Курс - {get_currency[upper_currency]} ({upper_currency})',
                    description=f'Один {get_currency[upper_currency]} на данный момент стоит **{round(data[upper_currency]["Value"], 2) / data[upper_currency]["Nominal"]}** рублей. ({round(data[upper_currency]["Value"] - data[upper_currency]["Previous"], 1)})',
                    fields=fields,
                    footer={"text": 'Вся информация взята с официального API ЦБ РФ.',
                            'icon_url': 'https://cdn.discordapp.com/attachments/894108349367484446/951452412714045460/unknown.png?width=493&height=491'},
                    view=view
                )
            )
        else:
            await send(inter,
                view=ui_message(
                    title='Курс... Так, стоп',
                    description="Такой валюты не существует! Попробуйте выбрать любую из валют (Кнопка ниже)",
                    view=view
                )
            )

    @app_commands.command(description="Переведу тебе всё, что можно!")
    async def translate(self, inter: discord.Interaction[Any], text: str, to_language: str, from_language: str = 'auto') -> None:
        bot = cast("Leyla", inter.client)
        google: Any = GoogleTranslator()
        data = await google.translate_async(text, to_language, from_language)

        await send(inter,
            view=await bot.embeds.simple(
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
    async def calculator(self, inter: discord.Interaction[Any], expression: str) -> None:
        bot = cast("Leyla", inter.client)
        async with bot.http_session().get(f'http://api.mathjs.org/v4/?expr={quote(expression)}') as response:
            data = await response.text()

        await send(inter,
            view=await bot.embeds.simple(
                title='Калькулятор',
                fields=[{"name": "Введённый пример", "value": expression, 'inline': True},
                        {'name': "Результат", "value": data, 'inline': True}]
            )
        )

    @boticord_info_cmd.command(name='server', description="Вывод информации о сервере с BotiCord'a!")
    async def boticord_server_info(self, inter: discord.Interaction[Any], guild: str | None = None) -> None:
        bot = cast("Leyla", inter.client)
        # исходная проверка get_guild(guild) недостижима: str-ключ никогда не находится в кэше гильдий
        if guild is None:
            if inter.guild is None:
                return
            guild = str(inter.guild.id)

        async with bot.http_session().get(f'https://api.boticord.top/v1/server/{guild}') as response:
            request = cast("dict[str, Any]", await response.json())

        if 'information' in request:
            links_array = [
                f"Инвайт: {request['information']['links']['invite']}" if request['information']['links'][
                    'invite'] else None,
                f"Твич: {request['information']['links']['twitch']}" if request['information']['links'][
                    'twitch'] else None,
                f"Стим: {request['information']['links']['steam']}" if request['information']['links'][
                    'steam'] else None,
                f"ВК: {request['information']['links']['vk']}" if request['information']['links']['vk'] else None,
                f"Сайт: {request['information']['links']['site']}" if request['information']['links'][
                    'site'] else None,
                f"Ютуб: {request['information']['links']['youtube']}" if request['information']['links'][
                    'youtube'] else None,
            ]
            md = cld.monthrange(datetime.now().year, datetime.now().month)[-1]
            fields = [
                {
                    "name": "Количество бампов (оценок) | До сброса (дней)",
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
                    "value": "\n".join([i for i in links_array if i is not None]),
                    "inline": True
                }
            ]

            if request['shortCode']:
                fields.append({"name": "Короткая ссылка", "value": f'https://bcord.cc/s/{request["shortCode"]}', "inline": True})

            # ветка с владельцем из оригинала была недостижима (str не бывает в client.guilds)
            embed = await bot.embeds.simple(
                title=request['information']['name'],
                description=BeautifulSoup(request['information']['longDescription']).text,
                url=f"https://boticord.top/server/{guild}",
                footer={"text": request['information']['shortDescription'],
                        'icon_url': inter.user.display_avatar.url},
                fields=fields,
                thumbnail=request['information']['avatar'] if request['information']['avatar'] else None,
            )
        else:
            raise CustomError("Сервера нет на ботикорд (или произошла какая-либо непредвиденная ошибка).")

        await send(inter, view=embed)

    @boticord_info_cmd.command(name='bot', description="Вывод информации о боте с BotiCord'a!")
    async def boticord_bot_info(self, inter: discord.Interaction[Any], bot: str | None = None) -> None:
        client = cast("Leyla", inter.client)
        async with client.http_session().get(f'https://api.boticord.top/v1/bot/{bot}') as response:
            request = cast("dict[str, Any]", await response.json())

        if 'information' in request:
            fetch_developers = [await client.fetch_user(i) for i in request["information"]["developers"]]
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

            embed = await client.embeds.simple(
                title=f'Информация о {bot}',
                description=BeautifulSoup(request['information']['longDescription'], 'lxml').text,
                footer={'text': request['information']['shortDescription'], 'icon_url': inter.user.display_avatar.url},
                fields=fields
            )
            await send(inter, view=embed)
        else:
            raise CustomError("Я не нашла ничего по такому запросу!")

    async def giveaway_check(self, interaction: discord.Interaction[Any], time: Any) -> None:
        # в оригинале сюда передаётся datetime (sleep его не принимает) — сохранено дословно
        await asyncio.sleep(time)
        bot = cast("Leyla", interaction.client)

        async for i in bot.config.db.guilds.giveaway.find({"time": {"$lte": datetime.now()}}):
            guild_id = i['guild']
            channel_id = i['channel']
            message_id = i['message_id']
            count = i['count']
            if not (isinstance(guild_id, int) and isinstance(channel_id, int) and isinstance(message_id, int) and isinstance(count, int)):
                continue

            if bot.get_guild(guild_id) in bot.guilds:
                channel = bot.get_channel(channel_id)
                if isinstance(channel, discord.abc.Messageable):
                    message = await channel.fetch_message(message_id)
                    embed = await bot.embeds.simple(
                        title='> Розыгрыш окончен!',
                        description=f"**Приз:** {i['prize']}\n**Победитель:** {''.join(random.choices([user.mention async for user in message.reactions[0].users()], k=count))}",
                    )
                    await message.edit(view=embed)

            await bot.config.db.guilds.giveaway.delete_one({"guild": guild_id, 'prize': i['prize']})


    @app_commands.command(name="giveaway", description="Можно всякие там розыгрыши делатц...")
    @app_commands.checks.has_permissions(manage_roles=True)
    async def utilities_giveaway(
        self, inter: discord.Interaction[Any],
        giveaway_channel: discord.TextChannel, prize: str,
        time: int, unit: Literal['Секунд', 'Минут', 'Часов', 'Дней'], prizes_count: int = 1
    ) -> None:
        if inter.guild is None:
            return
        if time <= 0:
            raise CustomError(r"Э! Ниже нуля нельзя! Время укажите, пожалуйста, корректное \🥺")
        else:
            time_convert: dict[str, datetime] = {
                'Секунд': datetime.now() + timedelta(seconds=time),
                'Минут': datetime.now() + timedelta(minutes=time),
                'Часов': datetime.now() + timedelta(hours=time),
                'Дней': datetime.now() + timedelta(days=time),
            }

            bot = cast("Leyla", inter.client)
            embed = await bot.embeds.simple(
                title='> Розыгрыш!',
                description=f"**Приз:** {prize}",
                footer={"text": f'До окончания: {time} {unit.lower()}', 'icon_url': inter.user.display_avatar.url}
            )
            message = await giveaway_channel.send(view=embed)
            await message.add_reaction('👍')
            await bot.config.db.guilds.giveaway.insert_one(
                {"guild": inter.guild.id, "count": prizes_count, "prize": prize, "time": time_convert[unit],
                 "channel": giveaway_channel.id,
                 "message_id": message.id}
            )
            self._background_tasks.add(asyncio.create_task(self.giveaway_check(inter, time_convert[unit])))

    @app_commands.command(name='role-info', description="Выдам информацию о любой роли на сервере")
    async def utilities_role_info(self, inter: discord.Interaction[Any], role: discord.Role) -> None:
        role_info_array = [
            f'Цвет роли: **{hex(role.color.value)}**',
            f'Интеграция: **{"Да" if role.is_integration() else "Нет"}**',
            f'Участников на этой роли: **{len(role.members)}**',
            f'ID роли: **{role.id}**',
            f'Упоминание роли: {role.mention}',
            f'Позиция: **{role.position}**',
            f'Роль создана: <t:{round(role.created_at.timestamp())}:D>'
        ]
        bot = cast("Leyla", inter.client)
        embed = await bot.embeds.simple(
            title=f"Информация о {role.name}",
            description='\n'.join(role_info_array),
            thumbnail=role.icon.url if role.icon else None,
        )

        await send(inter, view=embed)

    @app_commands.command(
        name='wikipedia',
        description="Найдётся всё!"
    )
    async def utilities_wiki(self, inter: discord.Interaction[Any], query: str) -> None:
        wiki.set_lang(prefix='ru')
        wiki_view = discord.ui.View()

        if len(wiki.search(query)):
            wiki_view.add_item(
                WikiDropdown(
                    wiki_options=[SelectOption(label=i) for i in wiki.search(query)],
                    author=inter.user
                )
            )
        else:
            wiki_view.add_item(discord.ui.Button(label='Ничего не найдено :(', disabled=True))

        await send(inter, view=wiki_view)


    async def reminder_task(self, inter: discord.Interaction[Any]) -> None:
        await asyncio.sleep(1)
        bot = cast("Leyla", inter.client)
        db = bot.config.db.guilds.reminder
        reminders = db.find({'time': {'$lte': datetime.now()}})

        async for reminder in reminders:
            ids = reminder['member']
            text = reminder['text']
            if not (isinstance(ids, int) and isinstance(text, str)):
                continue
            await bot.fetch_user(ids)
            #channel = await inter.client.fetch_channel(reminder['channel'])
            embed = await bot.embeds.simple(
                title='Вы ничего не забыли?',
                description='Вы просили меня, напомнить Вас о чём-то важном, наверное',
                fields=[{'name': 'Напоминание', 'value': text if len(text) < 1024 else text[:1023]+'...'}]
            )

            await send(inter, inter.user.mention, view=embed)
            return await db.delete_one(reminder)

    @utilities_reminder.command(
        name="set",
        description='Установка напоминания',
    )
    async def reminder_set(self, inter: discord.Interaction[Any], text: str, duration: int, unit: Literal['Секунд', 'Минут', 'Часов', 'Дней']) -> None:
        time_convert: dict[str, datetime] = {
            'Секунд': datetime.now() + timedelta(seconds=duration),
            'Минут': datetime.now() + timedelta(minutes=duration),
            'Часов': datetime.now() + timedelta(hours=duration),
            'Дней': datetime.now() + timedelta(days=duration)
        }
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        db = bot.config.db.guilds.reminder

        if not re.match(r'https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)', text):
            if duration <= 0:
                raise CustomError(r"Э! Ниже нуля нельзя! Продолжительность укажите, пожалуйста, корректную \🥺")
            else:
                await db.insert_one({"guild": inter.guild.id, "member": inter.user.id, "text": text, 'time': time_convert[unit], 'channel': inter.channel_id})
                await send(inter,
                    view=await bot.embeds.simple(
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
    async def invites_top_info(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return
        # uses у приглашения Optional[int] — отсутствующий считаем нулём
        invite_data = sorted(
            ((invite.uses or 0, str(invite.inviter), invite.url) for invite in await inter.guild.invites()),
            key=lambda pair: pair[0],
            reverse=True,
        )
        lines = [
            f'{number}. "{url.split("/")[-1]}" -> {inviter[0]} | {inviter[1]}'
            for number, (_uses, inviter, url) in enumerate(invite_data, start=1)
            if number <= 15
        ]

        bot = cast("Leyla", inter.client)
        await send(inter,
            view=await bot.embeds.simple(
                title="Топ тех, кто приглашал",
                description='```py\n' + '\n'.join(lines) + '```'
            )
        )


async def setup(bot: Any) -> None:
    await bot.add_cog(Utilities(bot))
