import aiohttp
from os import listdir
from datetime import datetime

import discord
import humanize
from discord.ext import commands
from discord.gateway import DiscordWebSocket
from jishaku.modules import find_extensions_in
from logg import Logger

from .classes.embeds import Embeds
from .classes import LeylaTasks
from .classes.another_embeds import LeylaEmbed
from .classes.custom_context import LeylaContext

from Tools.mobile_status import leyla_mobile_identify
from config import Config

# Сервер, на котором зарегистрированы приватные слэш-команды (owner, random-anime)
DEV_GUILD = discord.Object(id=864367089102749726)


class Leyla(commands.AutoShardedBot):
    def __init__(self, **kwargs):
        # Префикс вычисляется в get_prefix, но discord.py требует аргумент command_prefix
        kwargs.setdefault('command_prefix', commands.when_mentioned)
        super().__init__(**kwargs)
        self.log = Logger()

        self.config = Config()
        self.uptime = datetime.now()
        self.checks = LeylaTasks(self)
        self.embeds = Embeds(0xa8a6f0)
        self.session: aiohttp.ClientSession = None  # создаётся в setup_hook (нужен запущенный event loop)
        self.ignore_cogs = ['markov', 'reaction_translator']
        self.wavelink = None
        self.humanize = humanize.i18n.activate("ru_RU")
        self.embed = LeylaEmbed

        DiscordWebSocket.identify = leyla_mobile_identify

    async def setup_hook(self):
        self.session = aiohttp.ClientSession()

        for folder in listdir('cogs'):
            for cog in find_extensions_in(f'cogs/{folder}'):
                if not cog.split('.')[-1] in self.ignore_cogs:
                    try:
                        await self.load_extension(cog)
                        self.log.info(f'{cog} loaded!')
                    except Exception as e:
                        self.log.error(f'{folder}.{cog} fucked up by Hueila: {e}')

        # Аналог sync_commands=True из disnake
        await self.tree.sync()
        await self.tree.sync(guild=DEV_GUILD)

    async def close(self):
        if self.session is not None:
            await self.session.close()
        await super().close()

    def __getitem__(self, item: str) -> commands.Command:
        return self.get_command(item)

    def __delitem__(self, item: str) -> commands.Command:
        return self.remove_command(item)

    async def on_socket_raw_receive(self, data):
        message = discord.utils._from_json(data)
        return self.dispatch("socket_response", message)

    async def get_context(self, message, *, cls=LeylaContext):
        return await super().get_context(message, cls=cls)

    async def on_ready(self):
        await self.checks.start_tasks()

    async def get_prefix(self, message):
        prefix = 'l.'

        if message.guild:
            data = await self.config.DB.prefix.find_one({"_id": message.guild.id})
            if data:
                prefix = data['prefix']

        return commands.when_mentioned_or(*[prefix.lower(), prefix.upper()])(self, message)
