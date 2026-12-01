import sys
from os import environ
from pathlib import Path

import discord
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from leyla.core import Leyla  # noqa: E402

load_dotenv()


def build_bot() -> Leyla:
    """Собрать бота с базовыми настройками."""
    return Leyla(
        owner_ids=[598387707311554570],
        allowed_mentions=discord.AllowedMentions(
            everyone=False,
            replied_user=True,
            roles=False,
            users=True,
        ),
        strip_after_prefix=True,
        case_insensitive=True,
        status=discord.Status.online,
        intents=discord.Intents.all(),
        enable_debug_events=True,
        help_command=None,
    )


def main() -> None:
    """Точка входа (`uv run leyla`)."""
    build_bot().run(environ["TOKEN"])
