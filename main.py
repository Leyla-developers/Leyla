from os import environ

import discord
from dotenv import load_dotenv

from core import Leyla

load_dotenv()

bot = Leyla(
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
    help_command=None,  # справка — слэш-команда /help
)
bot.run(environ.get("TOKEN"))
