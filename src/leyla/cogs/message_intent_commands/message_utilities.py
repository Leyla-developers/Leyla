import asyncio
import platform
import random
import re
from contextlib import suppress
from datetime import datetime
from typing import TYPE_CHECKING, Any, cast

import discord
import psutil
from discord import app_commands
from discord.ext import commands

from leyla.tools.interactions import send
from leyla.tools.ui import message as ui_message
from leyla.tools.update_changer import updated_username

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class ProfileMenu(discord.ui.Select[Any]):
    def __init__(self, user: discord.abc.User) -> None:
        self.user = user
        super().__init__(
            placeholder="Выбрать пол",
            custom_id="gender",
            min_values=1,
            max_values=1,
            options=[
                discord.SelectOption(label="Мужской"),
                discord.SelectOption(label="Женский"),
            ],
        )

    async def callback(self, interaction: discord.Interaction[Any]) -> None:
        ru_to_eng = {"Мужской": "male", "Женский": "female"}

        db = cast("Leyla", interaction.client).config.db.members.gender

        if self.user.id == interaction.user.id:
            if await db.count_documents({"_id": interaction.user.id}) > 0:
                await db.update_one(
                    {"_id": interaction.user.id},
                    {"$set": {"gender": ru_to_eng[self.values[0]]}},
                )
            else:
                await db.insert_one(
                    {"_id": interaction.user.id, "gender": ru_to_eng[self.values[0]]}
                )

            await send(interaction, "Пол был указан.", ephemeral=True)
        else:
            await send(interaction, "Не пытайтесь поменять пол другим", ephemeral=True)


class MessageUtilities(
    commands.Cog,
    name="утилиты",
    description="Всякие ненужные, а может быть, и, вспомогательные команды",
):  # type: ignore
    def __init__(self, bot: Any) -> None:
        self.bot = bot

    COG_EMOJI = "🔧"

    @app_commands.command(name="afk", description="Встали в афк? Ну ладно, подождём.")
    @app_commands.describe(reason="Причина")
    async def message_utilities_afk_command(
        self, inter: discord.Interaction[Any], reason: str | None = None
    ) -> None:
        guild = inter.guild
        if guild is None:
            return

        if (
            await self.bot.config.db.members.afk.count_documents(
                {"guild": guild.id, "member": inter.user.id}
            )
            == 0
        ):
            await self.bot.config.db.members.afk.insert_one(
                {
                    "guild": guild.id,
                    "member": inter.user.id,
                    "reason": reason if reason else "Без причины",
                    "time": datetime.now(),
                }
            )

        await send(
            inter,
            view=await self.bot.embeds.simple(
                description=f"Я поставила вас в список AFK, ждём вашего возвращения :relaxed:\nПричина: {reason if reason else 'Без причины'}"
            ),
        )

    @app_commands.command(name="stats", description="Статистика бота")
    async def message_utilities_stats(self, inter: discord.Interaction[Any]) -> None:
        shard_names = {"0": "Стелла", "1": "Кристина", "2": "Виктория", "3": "Клэр"}
        guilds_info = (
            f"Количество серверов: **{len(self.bot.guilds)}**",
            f"Количество пользователей: **{len(self.bot.users)}**",
            f"Количество стикеров: **{len(self.bot.stickers)}**",
            f"Количество эмодзи: **{len(self.bot.emojis)}**",
        )
        about_me_info = (
            "Я создана: **13 июля, 2021 года.**",
            "[Мой сервер поддержки](https://discord.gg/43zapTjgvm)",
            f"Операционная система: **{platform.platform()}**",
            f"Язык программирования: **Python {platform.python_version()}**",
        )
        other_info = (
            f"Мой ID: **{self.bot.user.id}**",
            f"Количество слэш команд: **{len(self.bot.tree.get_commands())}**",
            f"Количество обычных команд: **{len(self.bot.commands)}**",
            f"Задержка: **{round(self.bot.latency * 1000, 2)}ms**",
            f"RAM: **{psutil.virtual_memory().percent}%**",
            f"CPU: **{psutil.Process().cpu_percent()}%**",
            f"Кластеров: **{len(self.bot.shards)}**",
        )
        embed = await self.bot.embeds.simple(
            title=f"Моя статистика и информация обо мне | Кластер сервера: {shard_names.get(str(inter.guild.shard_id), inter.guild.shard_id) if inter.guild else '—'}",
            description=f"Время, сколько я работаю - <t:{round(self.bot.uptime.timestamp())}:R> - ||спасите... ***моргнула 3 раза***||",
            url="https://leylabot.ml/",
            fields=[
                {
                    "name": "Информация о серверах",
                    "value": "\n".join(guilds_info),
                    "inline": True,
                },
                {
                    "name": "Информация про меня",
                    "value": "\n".join(about_me_info),
                    "inline": True,
                },
                {"name": "Всё прочее", "value": "\n".join(other_info), "inline": True},
            ],
            footer={
                "text": f"Мой создатель: {', '.join([updated_username(self.bot.get_user(i)) for i in self.bot.owner_ids])}",
                "icon_url": self.bot.user.display_avatar.url,
            },
        )

        await send(inter, view=embed)

    @app_commands.command(
        name="profile",
        description="Информация о вас во мне, как бы странно это не звучало",
    )
    @app_commands.describe(user="Пользователь (по умолчанию — вы)")
    async def message_utilities_profile(
        self, inter: discord.Interaction[Any], user: discord.User | discord.Member | None = None
    ) -> None:
        guild = inter.guild
        if guild is None:
            return

        user = user or inter.user
        members_db = self.bot.config.db.members

        view: discord.ui.View | None = None
        if inter.user.id == user.id:
            view = discord.ui.View()

            view.add_item(
                discord.ui.Button(
                    label="Указать биографию",
                    style=discord.ButtonStyle.blurple,
                    custom_id="bio_btn",
                )
            )
            view.add_item(
                discord.ui.Button(
                    label="Указать возраст",
                    style=discord.ButtonStyle.blurple,
                    custom_id="age_btn",
                )
            )
            view.add_item(ProfileMenu(user=user))

        warns_count = await self.bot.config.db.moderation.warns.count_documents(
            {"member": user.id}
        )
        warns_guild_count = await self.bot.config.db.moderation.warns.count_documents(
            {"guild": guild.id, "member": user.id}
        )

        gender = {"male": "Мужской", "female": "Женский"}
        gender_doc = await members_db.gender.find_one({"_id": user.id})
        gender_value = gender_doc["gender"] if gender_doc is not None else None
        get_gender = gender[gender_value] if isinstance(gender_value, str) else "Не указан"

        marry_doc = await self.bot.config.db.marriages.marries.find_one(
            {"$or": [{"_id": user.id}, {"mate": user.id}]}
        )
        partner_id = None
        if marry_doc is not None:
            key = {v: k for k, v in marry_doc.items()}[user.id]
            partner_id = marry_doc["_id"] if key == "mate" else marry_doc["mate"]
        if isinstance(partner_id, int):
            married_user = await self.bot.fetch_user(partner_id)
            marry_data = updated_username(married_user)
        else:
            marry_data = "Нет пары"

        badge_doc = await members_db.badges.find_one({"_id": user.id})
        if badge_doc is not None and isinstance(badge_doc["badges"], list):
            badge_data = " ".join(badge for badge in badge_doc["badges"] if isinstance(badge, str))
        else:
            badge_data = "Значков нет"

        level_data = await members_db.levels.find_one({"guild": guild.id, "member": user.id})

        if await members_db.levels.find_one({"_id": guild.id}):
            if user.bot:
                levels = "У ботов нет рангов("
            else:
                raw_lvl = level_data.get("lvl", 0) if level_data is not None else 0
                raw_xp = level_data.get("xp", 0) if level_data is not None else 0
                lvl = raw_lvl if isinstance(raw_lvl, int) else 0
                xp = raw_xp if isinstance(raw_xp, int) else 0
                levels = f"LVL: {lvl}\nXP: {xp} / {5 * (lvl ** 2) + 50 * lvl + 100}"
        else:
            levels = "Выключено"

        bio_doc = await members_db.bio.find_one({"guild": guild.id, "member": user.id})
        bio_value = bio_doc["bio"] if bio_doc is not None else None
        bio = bio_value if isinstance(bio_value, str) else "Биография не указана"

        age_doc = await members_db.age.find_one({"_id": user.id})
        age_value = age_doc["age"] if age_doc is not None else None
        age = age_value if isinstance(age_value, str) else "Возраст не указан"

        fields = [
            {"name": "Уровни", "value": levels, "inline": True},
            {
                "name": "Предупреждений",
                "value": f"Сервер: {warns_guild_count} | Глобально: {warns_count}",
                "inline": True,
            },
            {
                "name": "Статус в боте",
                "value": "Разработчик"
                if user.id in self.bot.owner_ids
                else "Это я! <:AVAVVAVA:919119257063792670>"
                if user.id == self.bot.user.id
                else "Пользователь",
                "inline": True,
            },
            {"name": "Вторая половинка", "value": str(marry_data), "inline": True},
            {"name": "Пол", "value": get_gender, "inline": True},
            {"name": "Возраст", "value": age, "inline": True},
        ]

        if badge_data != "Значков нет":
            fields.append({"name": "Значки", "value": badge_data, "inline": True})

        embed = await self.bot.embeds.simple(
            title=f"Профиль {user.name}",
            description=bio,
            thumbnail=user.display_avatar.url,
            footer={
                "text": "Всё защищено, правда-правда!",
                "icon_url": self.bot.user.avatar.url,
            },
            fields=fields,
        )

        if view is not None:
            for item in view.children:
                embed.add_item(item)

            await send(inter, view=embed)

            await asyncio.sleep(60)  # timeout от View не работает(

            view.children[0].disabled = True  # type: ignore
            view.children[1].disabled = True  # type: ignore
            view.children[2].disabled = True  # type: ignore

            await inter.edit_original_response(view=embed)
        else:
            await send(inter, view=embed)

    @commands.Cog.listener()
    async def on_interaction(self, inter: discord.Interaction[Any]) -> None:
        # В discord.py нет события on_button_click — ловим нажатия кнопок через on_interaction
        if inter.type is not discord.InteractionType.component:
            return

        custom_id = (inter.data or {}).get("custom_id")
        guild = inter.guild
        channel = inter.channel
        if guild is None or channel is None:
            return

        members_db = self.bot.config.db.members

        if custom_id == "bio_btn":
            await send(
                inter,
                "Напишите в чат вашу замечательную биографию! У вас есть 10 минут",
            )

            def bio_check(message: discord.Message) -> bool:
                return (
                    message.author.id == inter.user.id
                    and message.channel.id == channel.id
                )

            with suppress(asyncio.TimeoutError):
                msg = await self.bot.wait_for(
                    "message",
                    check=bio_check,
                    timeout=600,
                )

                if len(msg.content) > 2048:
                    await send(
                        inter,
                        "Слишком длинная биография, попробуй меньше **2048** символов!",
                    )
                else:
                    if (
                        await members_db.bio.count_documents(
                            {"guild": guild.id, "member": inter.user.id}
                        )
                        == 0
                    ):
                        await members_db.bio.insert_one(
                            {
                                "guild": guild.id,
                                "member": inter.user.id,
                                "bio": msg.content,
                            }
                        )
                    else:
                        await members_db.bio.update_one(
                            {"guild": guild.id, "member": inter.user.id},
                            {"$set": {"bio": msg.content}},
                        )

                    await msg.add_reaction("✅")

        if custom_id == "age_btn":
            await send(inter, "Введите в чат Ваш возраст. У вас минута")

            def age_check(message: discord.Message) -> bool:
                if message.author.id != inter.user.id:
                    return False
                int(message.content)  # нечисловой ввод отбраковываем ValueError-ом, как раньше
                return True

            with suppress(ValueError, asyncio.TimeoutError):
                age_msg = await self.bot.wait_for(
                    "message",
                    check=age_check,
                    timeout=60,
                )

                if int(age_msg.content) < 13:
                    await send(inter, "В смысле ты младше 13? Что ты тут делаешь?")
                elif int(age_msg.content) >= 120:
                    await send(inter, "Тиво-тиво? Сколько-сколько лет?")
                else:
                    if (
                        await members_db.age.count_documents({"_id": inter.user.id})
                        == 0
                    ):
                        await members_db.age.insert_one(
                            {"_id": inter.user.id, "age": age_msg.content}
                        )
                    else:
                        await members_db.age.update_one(
                            {"_id": inter.user.id}, {"$set": {"age": age_msg.content}}
                        )

                    await age_msg.add_reaction("✅")

    @app_commands.command(name="joke", description="Не смешно. Не смеёмся")
    async def message_utilities_joke(self, inter: discord.Interaction[Any]) -> None:
        await inter.response.defer()
        response = await self.bot.session.get(
            f"https://millionstatusov.ru/umor/page-{random.randint(1, 523)}.html"
        )
        data = await response.read()

        data = data.decode("utf-8")
        quote = random.choice(
            [
                i.strip()
                for i in re.findall(r'(?s)class="(?:t0|cont_text)">(.*?)<', data)
            ]
        )

        await send(inter, quote)

    @app_commands.command(
        name="idea", description="Предложить идею, которая придёт на сервер поддержки"
    )
    @app_commands.describe(text="Сама идея")
    async def message_utilities_idea(self, inter: discord.Interaction[Any], text: str) -> None:
        channel = self.bot.get_channel(864408517237800980)
        message = await channel.send(
            view=ui_message(
                f"Пришла новая идея от: **{inter.user.name}**\nС сервера: **{inter.guild.name if inter.guild else 'ЛС'}**\n\nСама идея: {text}"
            )
        )
        await message.add_reaction("👍")
        await message.add_reaction("👎")
        await send(
            inter,
            "Идея отправлена на [сервер поддержки](https://discord.gg/43zapTjgvm), спасибо!",
            ephemeral=True,
        )


async def setup(bot: Any) -> None:
    await bot.add_cog(MessageUtilities(bot))
