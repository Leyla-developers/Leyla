import random
import datetime
from typing import Literal, Optional

import discord
from discord import app_commands
from discord.ext import commands
from Tools.exceptions import CustomError
from Tools.buttons import Warns
from Tools.interactions import send


class Moderation(commands.Cog, name="модерация", description="Теперь можно давать не только в жопу, но и по ней!"):

    COG_EMOJI = "🔨"

    def __init__(self, bot):
        self.bot = bot

    async def warn_limit_action(self, interaction: discord.Interaction, member: discord.Member, timeout_duration: int):
        if await interaction.client.config.DB.warn_limit.count_documents({"_id": interaction.guild.id}) == 0:
            return
        else:
            user_data = await interaction.client.config.DB.warns.count_documents({"guild": interaction.guild.id, "member": member.id})
            data = await interaction.client.config.DB.warn_limit.find_one({"_id": interaction.guild.id})

            if data['limit'] <= user_data:
                match data['action']:
                    case 'mute':
                        if timeout_duration >= 0:
                            await member.timeout(datetime.timedelta(seconds=timeout_duration), reason=f'Лимит предупреждений (>={data["limit"]})')
                        else:
                            await member.timeout(datetime.timedelta(seconds=43600), reason=f'Лимит предупреждений (>={data["limit"]})')
                    case 'ban':
                        await member.ban(reason=f'Лимит предупреждений (>={data["limit"]})')
                    case 'kick':
                        await member.kick(reason=f'Лимит предупреждений (>={data["limit"]})')


    @app_commands.command(
        description="Можете теперь спокойно выдавать предупреждения uwu."
    )
    @app_commands.checks.has_permissions(ban_members=True)
    async def warn(self, inter: discord.Interaction, member: discord.Member, reason: Optional[str] = None):
        warn_id = random.randint(10000, 99999)
        embed = await inter.client.embeds.simple(title=f"(>-<)!!! {member.name} предупреждён!")
        embed.set_footer(text=f"ID: {warn_id} | {reason if reason else 'Нет причины'}")

        if inter.user == member:
            raise CustomError("Зачем вы пытаетесь себя предупредить?")
        elif inter.user.top_role <= member.top_role:
            raise CustomError("Ваша роль равна или меньше роли упомянутого участника.")
        else:
            warn_limits = {"timeout_duration": 42600}

            if await inter.client.config.DB.warn_limit.count_documents({"_id": inter.guild.id}) > 0:
                warn_limits = await inter.client.config.DB.warn_limit.find_one({"_id": inter.guild.id})

            embed.description = f"**{member.name}** было выдано предупреждение"
            await self.warn_limit_action(interaction=inter, member=member, timeout_duration=warn_limits['timeout_duration'])
            await inter.client.config.DB.warns.insert_one({"guild": inter.guild.id, "member": member.id, "reason": reason if reason else "Нет причины", "warn_id": warn_id})

        await send(inter, embed=embed)

    @app_commands.command(
        description="Просмотр всех предупреждений участника"
    )
    @app_commands.checks.has_permissions(ban_members=True)
    async def warns(self, inter: discord.Interaction, member: Optional[discord.Member] = None):
        member = member or inter.user

        if member.bot:
            raise CustomError("Невозможно просмотреть предупреждения **бота**")
        elif await inter.client.config.DB.warns.count_documents({"guild": inter.guild.id, "member": member.id}) == 0:
            raise CustomError("У вас/участника отсутствуют предупреждения.")
        else:
            warn_description = "Чтобы просмотреть все свои предупреждения, нажмите на кнопку ниже."

            embed = await inter.client.embeds.simple(
                title=f"Вилкой в глаз или... Предупреждения {member.name}",
                description=warn_description,
                thumbnail=member.display_avatar.url,
                footer={
                    "text": "Предупреждения участника",
                    "icon_url": inter.client.user.avatar.url
                }
            )

        await send(inter, embed=embed, view=Warns(member))

    @app_commands.command(description="Удаление предупреждений участника")
    @app_commands.checks.has_permissions(ban_members=True)
    async def unwarn(self, inter: discord.Interaction, member: discord.Member, warn_id: int):
        if inter.user == member:
            raise CustomError("Вы не можете снять предупреждение с себя.")
        elif await inter.client.config.DB.warns.count_documents({"guild": inter.guild.id, "member": member.id}) == 0:
            raise CustomError("У этого чудика нет предупреждений(")
        elif await inter.client.config.DB.warns.count_documents({"guild": inter.guild.id, "warn_id": warn_id}) == 0:
            raise CustomError("Такого warn-ID не существует.")
        else:
            await inter.client.config.DB.warns.delete_one({"guild": inter.guild.id, "member": member.id, "warn_id": warn_id})
            await send(inter, embed=await inter.client.embeds.simple(
                title=f"Снятие предупреждения с {member.name}",
                description="Предупреждение участника было снято! :з",
                footer={"text": f"Модератор: {inter.user.name}", "icon_url": inter.user.display_avatar.url}
            )
        )

    @app_commands.command(description="Кто-то намусорил в чате? Помогу очистить :)")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def clear(self, inter: discord.Interaction, messages_amount: int, member: Optional[discord.Member] = None):
        if messages_amount <= 0:
            raise CustomError("Как ты собрался очистить ноль или меньше сообщений?")
        else:
            if member:
                check = lambda m: m.author == member
            else:
                check = lambda m: m.author

            cleared_messages = await inter.channel.purge(limit=messages_amount, check=check)

        await send(inter, embed=await inter.client.embeds.simple(description=f"Я очистила **{len(cleared_messages)}** сообщений!"))

    @app_commands.command(name="timeout", description="Надоел нарушитель? Теперь ему можно заклеить рот!")
    @app_commands.checks.has_permissions(ban_members=True)
    async def discord_timeout(self,
                              inter: discord.Interaction,
                              member: discord.Member,
                              duration: int,
                              unit: Literal['Секунды', 'Минуты', 'Часы', 'Дни', 'Недели'],
                              reason: Optional[str] = None):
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
            embed=await inter.client.embeds.simple(
                title='Мут! (timeout)',
                description=f'Ротик {member.mention} был заклеен, и больше не сможет отработать!)',
                thumbnail=inter.user.display_avatar.url,
                footer={'text': f'А отрабатывал(-а) хорошо?', 'icon_url': member.display_avatar.url},
                fields=[{"name": "Время мута", "value": f'<t:{round(datetime.datetime.timestamp(datetime.datetime.now() + datetime.timedelta(seconds=units[unit])))}:R>', 'inline': True}, {"name": "Причина", "value": reason if reason else "Ещё и безпричинно...", 'inline': True}]
            )
        )

    @app_commands.command(description="Перепутали участника? Могу убрать с него закляпку :)")
    @app_commands.checks.has_permissions(ban_members=True)
    async def unmute(self, inter: discord.Interaction, member: discord.Member):
        await member.timeout(None)
        await send(inter, embed=await inter.client.embeds.simple(title='Мут снят!', description="Кляп с участника был снят, пусть пока радуется жизни, пока может..)"))

    @app_commands.command(description="Помогу поставить любой медленный режим на канал")
    @app_commands.checks.has_permissions(manage_messages=True)
    async def slowmode(self, inter: discord.Interaction, channel: discord.TextChannel, time: int, unit: Literal['Секунды', 'Минуты', 'Часы']):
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
            embed=await inter.client.embeds.simple(
                title='Ненавижу всё медленное!',
                description=f"Зачем вы так ограничиваете людей?(" if time > 0 else "Медленный режим был успешно убран!",
                fields=[{"name": "Время", "value": "Нолик :3, Вы убрали медленный режим" if time == 0 else f'{units[unit]} секунд'}]
            )
        )


async def setup(bot):
    await bot.add_cog(Moderation(bot))
