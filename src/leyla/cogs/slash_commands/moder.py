import datetime
import random
from typing import TYPE_CHECKING, Any, Literal, cast

import discord
from discord import app_commands
from discord.ext import commands

from leyla.tools.buttons import Warns
from leyla.tools.exceptions import CustomError
from leyla.tools.interactions import send
from leyla.tools.ui import message

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class Moderation(commands.Cog, name="модерация", description="Теперь можно давать не только в жопу, но и по ней!"):

    COG_EMOJI = "🔨"

    def __init__(self, bot: "Leyla") -> None:
        self.bot = bot

    async def warn_limit_action(self, interaction: discord.Interaction[Any], member: discord.Member, timeout_duration: int) -> None:
        client = cast("Leyla", interaction.client)
        guild = interaction.guild

        if guild is None:
            return

        if await client.config.db.moderation.warn_limit.count_documents({"_id": guild.id}) == 0:
            return
        else:
            user_data = await client.config.db.moderation.warns.count_documents({"guild": guild.id, "member": member.id})
            data = await client.config.db.moderation.warn_limit.find_one({"_id": guild.id})

            if data is None:
                return

            limit = data.get("limit")
            if not isinstance(limit, int):
                return

            if limit <= user_data:
                match data.get("action"):
                    case "mute":
                        if timeout_duration >= 0:
                            await member.timeout(datetime.timedelta(seconds=timeout_duration), reason=f'Лимит предупреждений (>={limit})')
                        else:
                            await member.timeout(datetime.timedelta(seconds=43600), reason=f'Лимит предупреждений (>={limit})')
                    case "ban":
                        await member.ban(reason=f'Лимит предупреждений (>={limit})')
                    case "kick":
                        await member.kick(reason=f'Лимит предупреждений (>={limit})')
                    case _:
                        pass

    @app_commands.command(
        description="Можете теперь спокойно выдавать предупреждения uwu."
    )
    @app_commands.checks.has_permissions(ban_members=True)
    async def warn(self, inter: discord.Interaction[Any], member: discord.Member, reason: str | None = None) -> None:
        warn_id = random.randint(10000, 99999)
        client = cast("Leyla", inter.client)
        guild = inter.guild
        moderator = inter.user

        if guild is None or not isinstance(moderator, discord.Member):
            return

        if inter.user == member:
            raise CustomError("Зачем вы пытаетесь себя предупредить?")
        elif moderator.top_role <= member.top_role:
            raise CustomError("Ваша роль равна или меньше роли упомянутого участника.")
        else:
            timeout_duration = 42600

            if await client.config.db.moderation.warn_limit.count_documents({"_id": guild.id}) > 0:
                warn_limits = await client.config.db.moderation.warn_limit.find_one({"_id": guild.id})
                configured_duration = warn_limits.get("timeout_duration") if warn_limits is not None else None

                if isinstance(configured_duration, int):
                    timeout_duration = configured_duration

            await self.warn_limit_action(interaction=inter, member=member, timeout_duration=timeout_duration)
            await client.config.db.moderation.warns.insert_one({"guild": guild.id, "member": member.id, "reason": reason if reason else "Нет причины", "warn_id": warn_id})

        await send(
            inter,
            view=await client.embeds.simple(
                title=f"(>-<)!!! {member.name} предупреждён!",
                description=f"**{member.name}** было выдано предупреждение",
                footer=f"ID: {warn_id} | {reason if reason else 'Нет причины'}"
            )
        )

    @app_commands.command(
        description="Просмотр всех предупреждений участника"
    )
    @app_commands.checks.has_permissions(ban_members=True)
    async def warns(self, inter: discord.Interaction[Any], member: discord.Member | None = None) -> None:
        client = cast("Leyla", inter.client)
        guild = inter.guild
        target = member or inter.user

        if guild is None or not isinstance(target, discord.Member):
            return

        if target.bot:
            raise CustomError("Невозможно просмотреть предупреждения **бота**")
        elif await client.config.db.moderation.warns.count_documents({"guild": guild.id, "member": target.id}) == 0:
            raise CustomError("У вас/участника отсутствуют предупреждения.")
        else:
            warn_description = "Чтобы просмотреть все свои предупреждения, нажмите на кнопку ниже."

            bot_user = client.user
            bot_avatar_url = bot_user.avatar.url if bot_user is not None and bot_user.avatar is not None else None

            view = message(
                title=f"Вилкой в глаз или... Предупреждения {target.name}",
                description=warn_description,
                thumbnail=target.display_avatar.url,
                footer={
                    "text": "Предупреждения участника",
                    "icon_url": bot_avatar_url
                },
                view=Warns(target)
            )

        await send(inter, view=view)

    @app_commands.command(description="Удаление предупреждений участника")
    @app_commands.checks.has_permissions(ban_members=True)
    async def unwarn(self, inter: discord.Interaction[Any], member: discord.Member, warn_id: int) -> None:
        client = cast("Leyla", inter.client)
        guild = inter.guild

        if guild is None:
            return

        if inter.user == member:
            raise CustomError("Вы не можете снять предупреждение с себя.")
        elif await client.config.db.moderation.warns.count_documents({"guild": guild.id, "member": member.id}) == 0:
            raise CustomError("У этого чудика нет предупреждений(")
        elif await client.config.db.moderation.warns.count_documents({"guild": guild.id, "warn_id": warn_id}) == 0:
            raise CustomError("Такого warn-ID не существует.")
        else:
            await client.config.db.moderation.warns.delete_one({"guild": guild.id, "member": member.id, "warn_id": warn_id})
            await send(inter, view=await client.embeds.simple(
                title=f"Снятие предупреждения с {member.name}",
                description="Предупреждение участника было снято! :з",
                footer={"text": f"Модератор: {inter.user.name}", "icon_url": inter.user.display_avatar.url}
            )
        )

    @app_commands.command(description="Кто-то намусорил в чате? Помогу очистить :)")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def clear(self, inter: discord.Interaction[Any], messages_amount: int, member: discord.Member | None = None) -> None:
        if messages_amount <= 0:
            raise CustomError("Как ты собрался очистить ноль или меньше сообщений?")

        channel = inter.channel
        if not isinstance(channel, (discord.TextChannel, discord.Thread)):
            return

        def check(m: discord.Message) -> bool:
            return m.author == member if member is not None else True

        cleared_messages = await channel.purge(limit=messages_amount, check=check)

        await send(inter, view=await cast("Leyla", inter.client).embeds.simple(description=f"Я очистила **{len(cleared_messages)}** сообщений!"))

    @app_commands.command(name="timeout", description="Надоел нарушитель? Теперь ему можно заклеить рот!")
    @app_commands.checks.has_permissions(ban_members=True)
    async def discord_timeout(self,
                              inter: discord.Interaction[Any],
                              member: discord.Member,
                              duration: int,
                              unit: Literal['Секунды', 'Минуты', 'Часы', 'Дни', 'Недели'],
                              reason: str | None = None) -> None:
        units = {
            "Секунды": duration,
            "Минуты": duration * 60,
            "Часы": duration * 3600,
            "Дни": duration * 86400,
            "Недели": duration * 604800,
        }

        await member.timeout(datetime.timedelta(seconds=units[unit]))
        await send(
            inter,
            view=await cast("Leyla", inter.client).embeds.simple(
                title='Мут! (timeout)',
                description=f'Ротик {member.mention} был заклеен, и больше не сможет отработать!)',
                thumbnail=inter.user.display_avatar.url,
                footer={'text': 'А отрабатывал(-а) хорошо?', 'icon_url': member.display_avatar.url},
                fields=[{"name": "Время мута", "value": f'<t:{round(datetime.datetime.timestamp(datetime.datetime.now() + datetime.timedelta(seconds=units[unit])))}:R>', 'inline': True}, {"name": "Причина", "value": reason if reason else "Ещё и безпричинно...", 'inline': True}]
            )
        )

    @app_commands.command(description="Перепутали участника? Могу убрать с него закляпку :)")
    @app_commands.checks.has_permissions(ban_members=True)
    async def unmute(self, inter: discord.Interaction[Any], member: discord.Member) -> None:
        await member.timeout(None)
        await send(inter, view=await cast("Leyla", inter.client).embeds.simple(title='Мут снят!', description="Кляп с участника был снят, пусть пока радуется жизни, пока может..)"))

    @app_commands.command(description="Помогу поставить любой медленный режим на канал")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def slowmode(self, inter: discord.Interaction[Any], channel: discord.TextChannel, time: int, unit: Literal['Секунды', 'Минуты', 'Часы']) -> None:
        units = {
            "Секунды": time,
            "Минуты": time * 60,
            "Часы": time * 3600,
        }

        if (unit == "Часы" and time > 6) or (unit == "Минуты" and time > 360) or (unit == "Секунды" and time > 3600):
            raise CustomError("Больше 6-ти часов быть не может")
        else:
            await channel.edit(slowmode_delay=units[unit])

        await send(
            inter,
            view=await cast("Leyla", inter.client).embeds.simple(
                title='Ненавижу всё медленное!',
                description="Зачем вы так ограничиваете людей?(" if time > 0 else "Медленный режим был успешно убран!",
                fields=[{"name": "Время", "value": "Нолик :3, Вы убрали медленный режим" if time == 0 else f'{units[unit]} секунд'}]
            )
        )


async def setup(bot: "Leyla") -> None:
    await bot.add_cog(Moderation(bot))
