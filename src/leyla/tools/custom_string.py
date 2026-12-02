from string import Template
from typing import TYPE_CHECKING, Any

import discord

from leyla.tools.update_changer import updated_username

if TYPE_CHECKING:
    from leyla.core.bot import Leyla


class MyTemplate(Template):
    delimiter = "["
    # typeshed ждёт Pattern[str], но на py3.10 runtime Template принимает строку
    pattern: Any = (
        r"""\[(?:(?P<escaped>\[) | (?P<named>[_a-z][_a-z0-9]*)\] | (?P<braced>[_a-z][_a-z0-9]*)\] | (?P<invalid>))"""
    )

def welcome_function(member: discord.Member, message: str) -> str:
    """Подставляет переменные участника в шаблон приветствия."""
    variables = {
        "memberMention": member.mention,
        "guildMembers": str(len(member.guild.members)),
        "guild": member.guild.name,
        "member": updated_username(member),
    }

    return MyTemplate(message).safe_substitute(variables)


async def level_string(bot: "Leyla", member: discord.Member) -> str:
    """Подставляет уровень и XP в шаблон сервера (пустая строка, если данных нет)."""
    levels = bot.config.db.members.levels
    data = await levels.find_one({"guild": member.guild.id, "member": member.id})
    template = await levels.find_one({"_id": member.guild.id})

    if data is None or template is None:
        return ""

    lvl = data.get("lvl")
    if not isinstance(lvl, int):
        return ""

    message = template.get("message")
    if not isinstance(message, str):
        return ""

    variables = {
        "memberMention": member.mention,
        "member": updated_username(member),
        "lvl": str(lvl),
        "xp": str(5 * (lvl**2) + 50 * lvl + 100),
    }

    return MyTemplate(message).safe_substitute(variables)


__all__ = ["MyTemplate", "level_string", "welcome_function"]

