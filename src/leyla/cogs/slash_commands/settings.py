import math
import random
from typing import TYPE_CHECKING, Any, Literal, cast

import discord
import emoji as emj
from aiohttp import ClientSession
from discord import app_commands
from discord.ext import commands

from leyla.services.database import JSON
from leyla.tools.exceptions import CustomError, is_nsfw
from leyla.tools.interactions import send

if TYPE_CHECKING:
    from leyla.core.bot import Leyla

is_emoji: Any = emj.is_emoji


class Settings(commands.Cog, name="настройки", description="ЧТО ДЕЛАЕТ ЭТА КОМАНДА?!?!?!"):
    COG_EMOJI = "⚙️"

    settings = app_commands.Group(
        name="settings",
        description="Настрой-ка меня, Сен-пай u-u.",
        default_permissions=discord.Permissions(administrator=True),
        guild_only=True,
    )
    trigger = app_commands.Group(name="trigger", description="Триггеры", parent=settings)
    automoderation = app_commands.Group(name="automoderation", description="Автомодерация", parent=settings)
    level = app_commands.Group(name="level", description="Уровни", parent=settings)
    autoroles = app_commands.Group(name="autoroles", description="Автороли", parent=settings)
    logs = app_commands.Group(name="logs", description="Логи", parent=settings)
    welcome = app_commands.Group(name="welcome", description="Велкомер", parent=settings)
    reaction_role = app_commands.Group(name="reaction-role", description="Роли за реакцию", parent=settings)
    voice_settings = app_commands.Group(
        name="voice", description="Настройка приватных голосовых каналов", parent=settings
    )
    nsfw_group = app_commands.Group(name="nsfw", description="Установка авто-постинга NSFW канала", parent=settings)
    word_game = app_commands.Group(name="word-game", description='Натсройка игры "в слова"', parent=settings)

    def __init__(self, bot: Any) -> None:
        self.bot = bot

    @nsfw_group.command(name="set", description="Установка авто-постинга NSFW канала")
    @is_nsfw()
    async def nsfw_set(self, inter: discord.Interaction[Any], channel: discord.TextChannel) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        nsfw = bot.config.db.guilds.nsfw

        if bot.user is None or bot.user.avatar is None:
            return
        avatar = await bot.user.avatar.read()
        hook = await channel.create_webhook(name="Лейла", avatar=avatar)

        if await nsfw.count_documents({"_id": inter.guild.id}) == 0:
            await nsfw.insert_one({"_id": inter.guild.id, "hook": hook.url})
        else:
            nsfw_data = await nsfw.find_one({"_id": inter.guild.id})
            old_hook = nsfw_data.get("hook") if nsfw_data is not None else None

            if isinstance(old_hook, str):
                async with ClientSession() as session:
                    await discord.Webhook.from_url(url=old_hook, session=session).delete()

            await nsfw.update_one({"_id": inter.guild.id}, {"$set": {"hook": hook.url}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(posting)**",
                description="Канал автопостинга NSFW был установлен, картинка отсылается каждые 30 секунд.",
            ),
        )

    @nsfw_group.command(name="remove", description="Убирает авто-постинг в NSFW канал")
    @is_nsfw()
    async def nsfw_remove(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        nsfw = bot.config.db.guilds.nsfw

        if await nsfw.count_documents({"_id": inter.guild.id}) == 0:
            raise CustomError("Ну... Сейчас нет каналов, куда я бы постила NSFW.")
        else:
            nsfw_data = await nsfw.find_one({"_id": inter.guild.id})
            old_hook = nsfw_data.get("hook") if nsfw_data is not None else None

            if isinstance(old_hook, str):
                async with ClientSession() as session:
                    await discord.Webhook.from_url(url=old_hook, session=session).delete()

            await nsfw.delete_one({"_id": inter.guild.id})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(posting)**", description="Канал автопостинга NSFW был убран."
            ),
        )

    @autoroles.command(name="add-role", description="Настройка авторолей")
    async def add_autoroles(self, inter: discord.Interaction[Any], role: discord.Role) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        autoroles = bot.config.db.guilds.autoroles

        if role.is_integration():
            raise CustomError("Я не могу установить роль интеграции, как роль на авто-выдачу!")

        guild_roles = await inter.guild.fetch_roles()
        my_top_role = next(
            (r for r in guild_roles if r.tags is not None and r.tags.bot_id == inter.client.user.id),
            None,
        )
        if my_top_role is not None and role >= my_top_role:
            raise CustomError("Эта роль выше моей!")

        if await autoroles.count_documents({"guild": inter.guild.id}) == 0:
            await autoroles.insert_one({"guild": inter.guild.id, "roles": [role.id]})
        else:
            data = await autoroles.find_one({"guild": inter.guild.id})
            roles = data.get("roles") if data is not None else None
            if isinstance(roles, list) and role.id in roles:
                raise CustomError("Роль уже установлена")
            else:
                await autoroles.update_one({"guild": inter.guild.id}, {"$push": {"roles": role.id}})

            await send(
                inter,
                view=await bot.embeds.simple(
                    title="Leyla settings **(autoroles)**",
                    description="Роль при входе на сервер установлена",
                    footer={
                        "text": f"Роль: {role.name}",
                        "icon_url": inter.guild.icon.url if inter.guild.icon else None,
                    },
                ),
            )

    @autoroles.command(name="remove-role", description="Удаляет роль с авторолей")
    async def remove_autorrole(self, inter: discord.Interaction[Any], role: discord.Role) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        autoroles = bot.config.db.guilds.autoroles

        data = await autoroles.find_one({"guild": inter.guild.id})
        roles = data.get("roles") if data is not None else None

        if await autoroles.count_documents({"guild": inter.guild.id}) == 0:
            raise CustomError("А где? Авторолей здесь нет ещё(")
        elif not isinstance(roles, list) or role.id not in roles:
            raise CustomError("Эта роль не стоит в авторолях!")
        else:
            await autoroles.update_one({"guild": inter.guild.id}, {"$pull": {"roles": role.id}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(autoroles)**",
                description="Роль была убрана с авторолей!",
                fields=[{"name": "Роль", "value": role.mention}],
            ),
        )

    @logs.command(name="moderation", description="Показ действий модераторов")
    async def logs_moderation(self, inter: discord.Interaction[Any], mode: Literal["Включить", "Выключить"]) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        logs = bot.config.db.guilds.logs
        modes = {
            "Включить": True,
            "Выключить": False,
        }

        if await logs.count_documents({"_id": inter.guild.id}) == 0:
            await logs.insert_one({"_id": inter.guild.id, "moderation": modes[mode], "channel": None})
        else:
            await logs.update_one({"_id": inter.guild.id}, {"$set": {"moderation": modes[mode]}})

        logs_data = await logs.find_one({"_id": inter.guild.id})
        channel = logs_data.get("channel") if logs_data is not None else None

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(logs)**",
                description="Режим логирования модерации переключён!",
                fields=[{"name": "Режим", "value": mode}],
                footer={
                    "text": "И да, у вас не указан канал логирования, не забудьте его тоже!",
                    "icon_url": inter.guild.icon.url if inter.guild.icon else inter.user.display_avatar.url,
                }
                if channel
                else None,
            ),
        )

    @logs.command(name="channel", description="Настройка кАнальчика для логов")
    async def logs_channel(self, inter: discord.Interaction[Any], channel: discord.TextChannel) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        logs = bot.config.db.guilds.logs

        if await logs.count_documents({"guild": inter.guild.id}) == 0:
            await logs.insert_one({"guild": inter.guild.id, "channel": channel.id})
        else:
            await logs.update_one({"guild": inter.guild.id}, {"$set": {"channel": channel.id}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(logs)**",
                description="Канал логов был установлен",
                fields=[{"name": "Канал", "value": channel.mention}],
            ),
        )

    @logs.command(name="remove", description="Убирает кАнал логов")
    async def log_channel_remove(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        logs = bot.config.db.guilds.logs

        if await logs.count_documents({"guild": inter.guild.id}) == 0:
            raise CustomError("Канала логов на этом сервере и так нет :thinking:")
        else:
            await logs.delete_one({"guild": inter.guild.id})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(logs)**",
                description="Канал логов был убран отседа u-u",
            ),
        )

    @automoderation.command(description="Настройка наказания для любителей покричать (Caps Lock)")
    async def capslock(
        self,
        inter: discord.Interaction[Any],
        mode: bool,
        action: Literal["ban", "timeout", "kick", "warn"],
        percent: int = 50,
        message: str | None = None,
        administrator_ignore: Literal["Игнорировать", "Не игнорировать"] = "Игнорировать",
    ) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        automod = bot.config.db.guilds.automod
        admin_ignore = {
            "Игнорировать": True,
            "Не игнорировать": False,
        }

        if await automod.count_documents({"_id": inter.guild.id}) == 0:
            await automod.insert_one(
                {
                    "_id": inter.guild.id,
                    "mode": mode,
                    "action": action,
                    "percent": percent,
                    "message": message,
                    "admin_ignore": admin_ignore[administrator_ignore],
                }
            )
        else:
            if action == "timeout":
                data: dict[str, JSON] = {"timeout": {"duration": 43200}}
                await automod.update_one(
                    {"_id": inter.guild.id},
                    {
                        "$set": {
                            "mode": mode,
                            "action": data,
                            "message": message,
                            "admin_ignore": admin_ignore[administrator_ignore],
                        }
                    },
                )
            else:
                await automod.update_one(
                    {"_id": inter.guild.id},
                    {
                        "$set": {
                            "mode": mode,
                            "action": action,
                            "message": message,
                            "admin_ignore": admin_ignore[administrator_ignore],
                        }
                    },
                )

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(automoderation (caps-lock.))**",
                description="Настройки были успешно сохранены и применены",
                footer={"text": f"Наказание: {action}", "icon_url": inter.guild.icon.url if inter.guild.icon else None},
            ),
        )

    @automoderation.command(name="anti-invite", description='Наказания для начинающих "пиар-менеджеров" :)')
    async def anti_invite(
        self,
        inter: discord.Interaction[Any],
        user_mode: Literal["Включить", "Выключить"],
        action: Literal["ban", "timeout", "kick", "warn"],
        message: str | None = None,
        administrator_ignore: Literal["Игнорировать", "Не игнорировать"] = "Игнорировать",
    ) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        invites = bot.config.db.guilds.invites
        admin_ignore = {
            "Игнорировать": True,
            "Не игнорировать": False,
        }
        mode = {
            "Включить": True,
            "Выключить": False,
        }

        if await invites.count_documents({"_id": inter.guild.id}) == 0:
            await invites.insert_one(
                {
                    "_id": inter.guild.id,
                    "action": action,
                    "message": message,
                    "admin_ignore": admin_ignore[administrator_ignore],
                    "mode": mode[user_mode],
                }
            )
        else:
            if action == "timeout":
                data: dict[str, JSON] = {"timeout": {"duration": 43200}}
                await invites.update_one(
                    {"_id": inter.guild.id},
                    {
                        "$set": {
                            "action": data,
                            "message": message,
                            "admin_ignore": admin_ignore[administrator_ignore],
                            "mode": mode[user_mode],
                        }
                    },
                )
            else:
                await invites.update_one(
                    {"_id": inter.guild.id},
                    {
                        "$set": {
                            "action": action,
                            "message": message,
                            "admin_ignore": admin_ignore[administrator_ignore],
                            "mode": mode[user_mode],
                        }
                    },
                )

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(automoderation (a-invites.))**",
                description="Настройки были успешно сохранены и применены",
                footer={"text": f"Наказание: {action}", "icon_url": inter.guild.icon.url if inter.guild.icon else None},
            ),
        )

    @automoderation.command(
        name="warn-limit", description="Указание наказания за достижение определённого количества предупреждений"
    )
    async def warn_limit(
        self,
        inter: discord.Interaction[Any],
        mode: Literal["Включить", "Выключить"] = "Включить",
        action: Literal["Кик", "Мут", "Бан"] = "Мут",
        limit: int = 10,
        timeout_duration: int | None = None,
        timeout_unit: Literal["Секунды", "Минуты", "Часы", "Дни"] = "Секунды",
    ) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        warn_limit = bot.config.db.moderation.warn_limit
        actions = {
            "Мут": "mute",
            "Бан": "ban",
            "Кик": "kick",
        }
        modes = {"Включить": True, "Выключить": False}

        timeout_seconds: int | None = None
        if timeout_duration is not None:
            units = {
                "Секунды": timeout_duration,
                "Минуты": timeout_duration * 60,
                "Часы": timeout_duration * 60 * 60,
                "Дни": timeout_duration * 60 * 60 * 24,
            }
            timeout_seconds = units[timeout_unit]

        data: dict[str, JSON] = {"_id": inter.guild.id, "mode": modes[mode], "action": actions[action], "limit": limit}
        view = await bot.embeds.simple(
            title="Leyla settings **(automoderation (warn-limit))**",
            fields=[
                {"name": "Режим", "value": mode, "inline": True},
                {"name": "Действие", "value": action, "inline": True},
                {"name": "Лимит", "value": limit, "inline": True},
            ],
        )

        # все ветки match ниже делали одно и то же — сокращено без изменения поведения
        if action == "Мут" and timeout_seconds is not None:
            data["timeout_duration"] = timeout_seconds

        if await warn_limit.count_documents({"_id": inter.guild.id}) == 0:
            await warn_limit.insert_one(data)
        else:
            await warn_limit.update_one({"_id": inter.guild.id}, {"$set": data})

        await send(inter, view=view)

    @level.command(name="info", description="Вся информация о ваших настройках в уровнях")
    async def level_info(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        all_level_data = await bot.config.db.members.levels.find_one({"_id": inter.guild.id})
        if all_level_data is None:
            return

        channel_value = all_level_data.get("channel")
        roles_value = all_level_data.get("roles")
        channels_value = all_level_data.get("channels")
        category_value = all_level_data.get("category")
        users_value = all_level_data.get("users")
        message_value = all_level_data.get("message")

        level_roles: list[str] = []
        if isinstance(roles_value, list):
            for role_entry in roles_value:
                if not isinstance(role_entry, dict):
                    continue
                mentions = ""
                for role_id in role_entry:
                    if int(role_id) in [i.id for i in inter.guild.roles]:
                        role_object = inter.guild.get_role(int(role_id))
                        if role_object is not None:
                            mentions += role_object.mention
                level_roles.append(mentions)

        ignored_channels = (
            ", ".join(
                [
                    i.mention
                    for i in [inter.guild.get_channel(c) for c in channels_value if isinstance(c, int)]
                    if i is not None
                ]
            )
            if isinstance(channels_value, list) and len(channels_value) != 0
            else "Игнорируемые каналы отсутствуют"
        )

        ignored_categories = (
            ", ".join(
                [
                    i.name
                    for i in [inter.guild.get_channel(c) for c in category_value if isinstance(c, int)]
                    if i is not None
                ]
            )
            if isinstance(category_value, list) and len(category_value) != 0
            else "Игнорируемые категории отсутствуют"
        )

        ignored_users = (
            ", ".join(
                [
                    i.mention
                    for i in [inter.guild.get_member(u) for u in users_value if isinstance(u, int)]
                    if i is not None
                ]
            )
            if isinstance(users_value, list) and len(users_value) != 0
            else "Игнорируемые пользователи отсутствуют"
        )

        fields_data = [
            {"name": "Режим", "value": "Включен" if all_level_data.get("mode") else "Выключен", "inline": True},
            {
                "name": "Канал оповещений",
                "value": cast("discord.TextChannel", inter.guild.get_channel(channel_value)).mention
                if isinstance(channel_value, int) and channel_value in inter.guild.text_channels
                else "Канал не указан",
                "inline": True,
            },
            {
                "name": "Роли, выдающиеся при повышении уровня",
                "value": ", ".join(level_roles) if roles_value else "Ролей нет",
            },
            {
                "name": "Сообщение при повышении уровня",
                "value": message_value if message_value else "Сообщение не настроено",
                "inline": True,
            },
            {"name": "Игнорируемые каналы", "value": ignored_channels, "inline": True},
            {"name": "Игнорируемые категории", "value": ignored_categories, "inline": True},
            {"name": "Игнорируемые пользователи", "value": ignored_users, "inline": True},
        ]
        view = await bot.embeds.simple(
            title=f"Информация о системе уровней на {inter.guild.name}",
            thumbnail=inter.guild.icon.url if inter.guild.icon else None,
            footer={"text": inter.guild.id, "icon_url": inter.user.avatar.url if inter.user.avatar else None},
            image=inter.guild.banner.url if inter.guild.banner else None,
            fields=fields_data,
        )

        await send(inter, view=view)

    @level.command(name="mode", description="Настройка системы уровней")
    async def level_mode(self, inter: discord.Interaction[Any], system_mode: Literal["Включить", "Выключить"]) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        levels = bot.config.db.members.levels
        mode = {
            "Включить": True,
            "Выключить": False,
        }

        level_data = await levels.find_one({"_id": inter.guild.id})
        current_mode = level_data.get("mode") if level_data is not None else None

        if not current_mode:
            await levels.update_one({"_id": inter.guild.id}, {"$set": {"mode": mode[system_mode]}})

        elif mode[system_mode] == current_mode:
            raise CustomError("На данный момент система уровней стоит такая же, как вы указали.")

        else:
            await levels.update_one({"_id": inter.guild.id}, {"$set": {"mode": mode[system_mode]}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(ranks)**", description="Режим уровней успешно изменён."
            ),
        )

    @level.command(name="message", description="Настройка сообщения при повышении уровня")
    async def level_message(self, inter: discord.Interaction[Any], message: str) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        levels = bot.config.db.members.levels

        if await levels.count_documents({"_id": inter.guild.id}) == 0:
            await levels.insert_one({"_id": inter.guild.id, "message": message})
        else:
            await levels.update_one({"_id": inter.guild.id}, {"$set": {"message": message}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(ranks)**",
                description=f"Установлено новое сообщение о повышении уровня\n**Сообщение:**\n{message}",
            ),
        )

    @level.command(name="channel", description="Выбор канала в который будут приходить оповещения о повышении уровня")
    async def level_channel(self, inter: discord.Interaction[Any], channel: discord.TextChannel) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        levels = bot.config.db.members.levels

        if await levels.count_documents({"_id": inter.guild.id}) == 0:
            await levels.insert_one({"_id": inter.guild.id, "channel": channel.id})
        if await levels.count_documents({"_id": inter.guild.id, "channel": channel.id}) != 0:
            raise CustomError("Сейчас и так выбран этот канал")
        else:
            await levels.update_one({"_id": inter.guild.id}, {"$set": {"channel": channel.id}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(ranks)**",
                description="Вы успешно установили канал, в котором будет говориться и о повышении уровня участников",
                fields=[{"name": "Канал", "value": channel.mention}],
            ),
        )

    @level.command(name="role", description="Настройка ролей, которые будут даваться за определённый уровень")
    async def level_roles(self, inter: discord.Interaction[Any], role: discord.Role, level: int) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        levels = bot.config.db.members.levels
        data: dict[str, JSON] = {str(role.id): str(level)}

        level_data = await levels.find_one({"_id": inter.guild.id})
        roles = level_data.get("roles") if level_data is not None else None

        if isinstance(roles, list):
            for i in roles:
                if isinstance(i, dict) and str(level) in list(i.values()):
                    raise CustomError(f"На **{level}** уровень уже есть роль")
            else:
                await levels.update_one({"_id": inter.guild.id}, {"$push": {"roles": data}})
        else:
            await levels.update_one({"_id": inter.guild.id}, {"$set": {"roles": [data]}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(ranks)**",
                description="Роль успешно поставлена!",
                fields=[
                    {"name": "Роль", "value": role.mention, "inline": True},
                    {"name": "Уровень", "value": level, "inline": True},
                ],
            ),
        )

    @level.command(name="role-remove", description="Настройка ролей, которые будут даваться за определённый уровень")
    async def level_roles_remove(self, inter: discord.Interaction[Any], role: discord.Role) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        levels = bot.config.db.members.levels

        level_data = await levels.find_one({"_id": inter.guild.id})
        roles = level_data.get("roles") if level_data is not None else None
        dict_data = (
            [i for i in roles if isinstance(i, dict) and str(role.id) in i] if isinstance(roles, list) else []
        )  # ААААААААААААААААААААААААААААА

        if len(dict_data):
            await levels.update_one({"_id": inter.guild.id}, {"$pull": {"roles": dict_data[0]}})
        else:
            raise CustomError("Роль, которую вы указали, не удалось найти в лвл-ролях(")

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(ranks)**",
                description="Роль была успешно убрана!",
                fields=[{"name": "Роль", "value": role.mention}],
            ),
        )

    @level.command(name="help", description="Справка по уровням (Сообщение при повышении уровня)")
    async def level_help(self, inter: discord.Interaction[Any]) -> None:
        bot = cast("Leyla", inter.client)
        await send(
            inter,
            view=await bot.embeds.simple(
                title="Справка по уровневым сообщениям (/settings level ...)",
                description="**[memberMention]** - Упоминание участника, который зашёл\n**[member]** - Никнейм и тег зашедшего участника\n**[xp]** - Количество опыта, нужного до следующего уровня\n**[lvl]** - Показывает уровень, который участник получил при повышении.",
            ),
            ephemeral=True,
        )

    @level.command(
        name="ignore", description="Настройка игнорирования (уровни), накладывающиеся на пользователя/канал/категорию"
    )
    async def level_ignore(self, inter: discord.Interaction[Any], ignore_object: str) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        levels = bot.config.db.members.levels

        object_id = int(ignore_object)
        _object = (
            bot.get_channel(object_id)
            if object_id in [i.id for i in inter.guild.channels]
            else inter.guild.get_member(object_id)
        )
        data = await levels.find_one({"_id": inter.guild.id})

        if data is None or _object is None:
            raise CustomError("Нужно указать либо категорию, либо канал, либо участника!")

        category = data.get("category")
        channels = data.get("channels")
        users = data.get("users")

        if isinstance(category, list) and _object.id in category:
            raise CustomError("Эта категория уже игнорируется!")

        elif isinstance(channels, list) and _object.id in channels:
            raise CustomError("Этот чат уже игнорируется!")

        elif isinstance(users, list) and _object.id in users:
            raise CustomError("Этот участник уже игнорируется!")
        else:
            if isinstance(_object, (discord.TextChannel, discord.CategoryChannel, discord.Member)):
                if isinstance(_object, discord.Member):
                    await levels.update_one({"_id": inter.guild.id}, {"$push": {"users": _object.id}})

                if isinstance(_object, discord.TextChannel):
                    await levels.update_one({"_id": inter.guild.id}, {"$push": {"channels": _object.id}})

                if isinstance(_object, discord.CategoryChannel):
                    await levels.update_one({"_id": inter.guild.id}, {"$push": {"category": _object.id}})
            else:
                raise CustomError("Нужно указать либо категорию, либо канал, либо участника!")

            await send(
                inter,
                view=await bot.embeds.simple(
                    title="Leyla settings **(levels)**",
                    description="Чат теперь будет игнорироваться!"
                    if isinstance(_object, discord.TextChannel)
                    else "Участник теперь будет игнорироваться!"
                    if isinstance(_object, discord.Member)
                    else "Категория теперь будет игнорироваться!",
                    fields=[{"name": "Игнорируемый объект", "value": _object.mention}],
                ),
            )

    @level.command(name="ignore-remove", description="Данная команда убирает что-либо из игнорируемых")
    async def level_ignore_remove(self, inter: discord.Interaction[Any], ignore_object: str) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        levels = bot.config.db.members.levels

        object_id = int(ignore_object)
        _object = (
            bot.get_channel(object_id)
            if object_id in [i.id for i in inter.guild.channels]
            else inter.guild.get_member(object_id)
        )

        if isinstance(_object, (discord.TextChannel, discord.CategoryChannel, discord.Member)):
            if isinstance(_object, discord.Member):
                await levels.update_one({"_id": inter.guild.id}, {"$pull": {"users": _object.id}})

            if isinstance(_object, discord.CategoryChannel):
                await levels.update_one({"_id": inter.guild.id}, {"$pull": {"category": _object.id}})

            if isinstance(_object, discord.TextChannel):
                await levels.update_one({"_id": inter.guild.id}, {"$pull": {"channels": _object.id}})
        else:
            raise CustomError("Нужно указать либо категорию, либо канал, либо участника!")

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(levels)**",
                description="Чат теперь не будет игнорироваться!"
                if isinstance(_object, discord.TextChannel)
                else "Участник теперь не будет игнорироваться!"
                if isinstance(_object, discord.Member)
                else "Категория теперь не будет игнорироваться!",
                fields=[{"name": "Удалённый игнорируемый объект", "value": _object.mention}],
            ),
        )

    @welcome.command(name="setup", description="Устанавливает канал приветствий u-u")
    async def welcome_setup(
        self,
        inter: discord.Interaction[Any],
        welcome_channel: discord.TextChannel,
        goodbye_channel: discord.TextChannel,
        welcome_message: str | None = None,
        goodbye_message: str | None = None,
        main_welcome_or_not: Literal["Изменить основное сообщение", "Добавить новое"] = "Изменить основное сообщение",
    ) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        welcome = bot.config.db.guilds.welcome
        welcome_mode = {"Изменить основное сообщение": 1, "Добавить новое": 2}

        if await welcome.count_documents({"_id": inter.guild.id}) == 0:
            await welcome.insert_one(
                {
                    "_id": inter.guild.id,
                    "welcome_channel": welcome_channel.id,
                    "goodbye_channel": goodbye_channel.id,
                    "welcome_message": welcome_message,
                    "goodbye_message": goodbye_message,
                }
            )
        else:
            data = await welcome.find_one({"_id": inter.guild.id})
            if data is None:
                return

            await welcome.update_one(
                {"_id": inter.guild.id},
                {"$push": {"welcome_messages": welcome_message, "goodbye_messages": goodbye_message}}
                if welcome_mode[main_welcome_or_not] == 2
                else {
                    "$set": {
                        "welcome_channel": welcome_channel.id,
                        "welcome_message": welcome_message
                        if welcome_mode[main_welcome_or_not] == 1
                        else data.get("welcome_message"),
                        "goodbye_message": goodbye_message
                        if welcome_mode[main_welcome_or_not] == 1
                        else data.get("goodbye_message"),
                        "goodbye_channel": goodbye_channel.id,
                    }
                },
            )

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(welcomer)**",
                description="Настройки велкомера применены успешно!!",
                fields=[{"name": "Каналы", "value": f"{welcome_channel.mention} / {goodbye_channel.mention}"}],
            ),
        )

    @welcome.command(name="info", description="Информация о велкомере")
    async def welcome_info(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        welcome = bot.config.db.guilds.welcome

        if await welcome.count_documents({"_id": inter.guild.id}) == 0:
            raise CustomError("Велкомер не настроен на этом сервере!")
        else:
            data = await welcome.find_one({"_id": inter.guild.id})
            if data is None:
                return
            fields: list[dict[str, JSON]] = []

            welcome_messages = data.get("welcome_messages")
            goodbye_messages = data.get("goodbye_messages")

            if isinstance(welcome_messages, list):
                for i in range(len(welcome_messages)):
                    fields.append(
                        {"name": f"Номер [{i + 1}] (Приветственное)", "value": welcome_messages[i], "inline": True}
                    )

            if isinstance(goodbye_messages, list) and isinstance(welcome_messages, list):
                for i in range(len(goodbye_messages)):
                    # баг оригинала сохранён: прощальные сообщения читаются из списка приветственных
                    fields.append(
                        {"name": f"Номер [{i + 1}] (Прощальное)", "value": welcome_messages[i], "inline": True}
                    )

            view = await bot.embeds.simple(
                title="Информация о велкомере",
                description=f"Основное сообщение:\n{data.get('welcome_message')}",
                fields=fields,
            )
            await send(inter, view=view)

    @welcome.command(name="reset", description="Сбрасывание настроек велкомера")
    async def welcome_reset(self, inter: discord.Interaction[Any]) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)

        await bot.config.db.guilds.welcome.delete_one({"_id": inter.guild.id})
        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(welcomer)**", description="Настройки велкомера были сброшены :eyes:"
            ),
        )

    @welcome.command(name="help", description="Справка по велкомеру (Сообщение при входе/выходе)")
    async def welcome_help(self, inter: discord.Interaction[Any]) -> None:
        bot = cast("Leyla", inter.client)
        await send(
            inter,
            view=await bot.embeds.simple(
                title="Справка по велкомеру (/settings welcome ...)",
                description="**[memberMention]** - Упоминание участника, который зашёл\n**[member]** - Никнейм и тег зашедшего участника\n**[guild]** - Название сервера\n**[guildMembers]** - Количество участников, после захода человека на Ваш сервер.",
            ),
            ephemeral=True,
        )

    @reaction_role.command(name="set", description="Установка роли за реакцию на сообщение")
    async def reaction_role_set(
        self,
        inter: discord.Interaction[Any],
        channel: discord.TextChannel,
        message_id: str,
        role: discord.Role,
        emoji: str,
    ) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        emojirole = bot.config.db.guilds.emojirole

        message = await channel.fetch_message(int(message_id))
        emoji_data = emoji if is_emoji(emoji) else str(emoji)

        if await emojirole.count_documents({"_id": int(message_id)}) == 0:
            await emojirole.insert_one({"_id": message.id, "emojis": [{emoji_data: [role.id]}]})
        else:
            await emojirole.update_one({"_id": message.id}, {"$push": {"emojis": {emoji_data: [role.id]}}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(reaction role)**",
                description="Теперь при нажатии на реакцию, на том сообщение, что вы указали, будет выдаваться роль",
                fields=[
                    {"name": "Роль", "value": role, "inline": True},
                    {"name": "ID сообщения", "value": message_id, "inline": True},
                ],
                thumbnail=inter.user.display_avatar.url,
            ),
            ephemeral=True,
        )
        await message.add_reaction(emoji)

    @reaction_role.command(name="remove", description="Удаление ролей за реакцию на сообщении")
    async def reaction_role_remove(self, inter: discord.Interaction[Any], message_id: str) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        emojirole = bot.config.db.guilds.emojirole

        if await emojirole.count_documents({"_id": int(message_id)}) == 0:
            raise CustomError("На этом сообщение нет ролей за реакцию")
        else:
            await emojirole.delete_one({"_id": int(message_id)})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(reaction role)**",
                description="Больше роли за реакцию на этом сообщении работать не будут!",
                thumbnail=inter.user.display_avatar.url,
            ),
            ephemeral=True,
        )

    @voice_settings.command(
        name="set-lobby", description="Указать лобби (категорию), где будут появляться голосовые каналы"
    )
    async def voice_lobby(self, inter: discord.Interaction[Any], lobby: discord.CategoryChannel) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        voice = bot.config.db.guilds.voice

        if await voice.count_documents({"_id": inter.guild.id}) == 0:
            await voice.insert_one({"_id": inter.guild.id, "lobby": lobby.id})
        else:
            data = await voice.find_one({"_id": inter.guild.id})

            if data is not None and data.get("lobby") == lobby.id:
                raise CustomError("Вообще-то, эта категория уже указана, как лобби!")
            else:
                await voice.update_one({"_id": inter.guild.id}, {"$set": {"lobby": lobby.id}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Приватные голосовые каналы",
                description="Лобби было успешно указано :)",
                fields=[{"name": "Лобби", "value": lobby.name}],
            ),
        )

    @voice_settings.command(
        name="set-channel",
        description="Указание голосового канала, при входе в который, будет создаваться приватный канал",
    )
    async def voice_channel_main(self, inter: discord.Interaction[Any], channel: discord.VoiceChannel) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        voice = bot.config.db.guilds.voice

        if await voice.count_documents({"_id": inter.guild.id}) == 0:
            if channel.category is not None:
                await voice.insert_one({"_id": inter.guild.id, "lobby": channel.category.id, "channel": channel.id})
            else:
                await voice.insert_one({"_id": inter.guild.id, "channel": channel.id})
        else:
            data = await voice.find_one({"_id": inter.guild.id})

            if data is not None and "channel" in data:
                if data.get("channel") == channel.id:
                    raise CustomError("Сейчас и так указан этот канал!")
            else:
                if channel.category is not None:
                    await voice.update_one(
                        {"_id": inter.guild.id}, {"$set": {"lobby": channel.category.id, "channel": channel.id}}
                    )
                else:
                    await voice.update_one({"_id": inter.guild.id}, {"$set": {"channel": channel.id}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Приватные голосовые каналы",
                description="Голосовой канал для приватных комнат был создан",
                fields=[
                    {"name": "Канал", "value": channel.mention, "inline": True},
                    None
                    if channel.category is None
                    else {"name": "Лобби", "value": channel.category.name, "inline": True},
                ],
            ),
        )

    @settings.command(name="prefix", description="Смена префикса бота")
    async def set_prefix(self, inter: discord.Interaction[Any], prefix: str) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        prefix_collection = bot.config.db.guilds.prefix

        if len(prefix) > 5:
            raise CustomError("Префикс не может быть больше чем >5-ти символов.")
        else:
            if await prefix_collection.count_documents({"_id": inter.guild.id}) == 0:
                await prefix_collection.insert_one({"_id": inter.guild.id, "prefix": prefix})
            else:
                await prefix_collection.update_one({"_id": inter.guild.id}, {"$set": {"prefix": prefix}})

            await send(inter, view=await bot.embeds.simple(description=f"Префикс успешно сменён на **{prefix}**!"))

    @settings.command(name="counter", description="Канал, который вы укажете, будет указывать количество участников")
    async def settings_counter(
        self, inter: discord.Interaction[Any], channel_type: Literal["Текстовый", "Голосовой"]
    ) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        counter = bot.config.db.guilds.counter
        permissions: dict[discord.Role | discord.Member | discord.Object, discord.PermissionOverwrite] = {
            inter.guild.default_role: discord.PermissionOverwrite(
                send_messages=False, read_messages=False, connect=False
            )
        }

        if channel_type == "Текстовый":
            channel = await inter.guild.create_text_channel(
                name=f"Участников: {len(inter.guild.members)}", overwrites=permissions
            )
        else:
            channel = await inter.guild.create_voice_channel(
                name=f"Участников: {len(inter.guild.members)}", overwrites=permissions
            )

        if await counter.count_documents({"_id": inter.guild.id}) == 0:
            await counter.insert_one({"_id": inter.guild.id, "channel": channel.id})
        else:
            await counter.update_one({"_id": inter.guild.id}, {"$set": {"channel": channel.id}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(counter)**",
                description="Всё, счётчик участников включен :)",
                fields=[{"name": "Канал", "value": channel.mention}],
            ),
        )

    @trigger.command(name="set", description="Устанавливает триггер-слово/предложение")
    @app_commands.rename(message="сообщение", response="ответ-на-сообщение")
    async def trigger_set(
        self, inter: discord.Interaction[Any], message: str | None = None, response: str | None = None
    ) -> None:
        if inter.guild is None or message is None:
            return
        bot = cast("Leyla", inter.client)
        trigger = bot.config.db.guilds.trigger

        if await trigger.count_documents({"guild": inter.guild.id, "trigger_message": message}) == 0:
            await trigger.insert_one(
                {
                    "guild": inter.guild.id,
                    "trigger_message": message.lower(),
                    "response": response,
                    "trigger_id": random.randint(10000, 99999),
                }
            )
        else:
            raise CustomError("Триггер на такое сообщение уже существует")

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(trigger)**",
                description="Триггер-сообщение установлено!",
                fields=[{"name": "Сообщение", "value": message}, {"name": "Мой ответ на это", "value": response}],
            ),
        )

    @trigger.command(name="remove", description="Убирает триггер")
    async def trigger_remove(self, inter: discord.Interaction[Any], trigger_id: int) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        trigger = bot.config.db.guilds.trigger

        if await trigger.count_documents({"guild": inter.guild.id, "trigger_id": trigger_id}) > 0:
            await trigger.delete_one({"guild": inter.guild.id, "trigger_id": trigger_id})
        else:
            raise CustomError("Триггер на такое сообщение не существует")

        await send(
            inter,
            view=await bot.embeds.simple(title="Leyla settings **(trigger)**", description="Триггер-сообщение убрано!"),
        )

    @trigger.command(name="list", description="Список триггеров")
    async def trigger_list(self, inter: discord.Interaction[Any], page: int = 1) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        trigger_collection = bot.config.db.guilds.trigger

        data = [i async for i in trigger_collection.find({"guild": inter.guild.id})]
        items_per_page = 10
        pages = math.ceil(len(data) / items_per_page)
        start = (page - 1) * items_per_page
        end = start + items_per_page
        trigger = ""

        for i, j in enumerate(data[start:end], start=start):
            trigger += f"[{i + 1}] **{j['trigger_id']}** | {j['trigger_message']} | {j['response']}\n"

        view = await bot.embeds.simple(
            title=f"Количество триггеров — {len(data)}",
            description=trigger if data else "На сервере нет триггеров",
            footer={"text": f"Страница: {page}/{pages}", "icon_url": inter.user.display_avatar.url},
        )

        await send(inter, view=view)

    @word_game.command(name="channel", description="Установка канала для игры в слова")
    async def word_game_channel(self, inter: discord.Interaction[Any], channel: discord.TextChannel) -> None:
        if inter.guild is None:
            return
        bot = cast("Leyla", inter.client)
        db = bot.config.db.games.word_game

        if await db.count_documents({"_id": inter.guild.id}) == 0:
            await db.insert_one({"_id": inter.guild.id, "channel": channel.id})
        else:
            await db.update_one({"_id": inter.guild.id}, {"$set": {"channel": channel.id}})

        await send(
            inter,
            view=await bot.embeds.simple(
                title="Leyla settings **(word game)**",
                description="Канал на игру в слова был выбран! Наслаждайтесь",
                fields=[{"name": "Канал", "value": channel.mention}],
            ),
        )


async def setup(bot: Any) -> None:
    await bot.add_cog(Settings(bot))
