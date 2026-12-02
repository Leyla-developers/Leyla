from contextlib import suppress
from datetime import datetime
from pathlib import Path
from typing import Any

import aiohttp
import discord
from discord.ext import commands
from logg import Logger

from leyla.config import Config
from leyla.core.classes import Embeds, LeylaTasks
from leyla.core.tree import LeylaTree
from leyla.services.ads import Ads
from leyla.tools import ui

DEV_GUILD = discord.Object(id=864367089102749726)


def find_extensions(package: str, path: Path) -> list[str]:
    """Dotted-имена модулей-расширений внутри каталога ``path`` пакета ``package``."""
    extensions: list[str] = []

    for entry in sorted(path.iterdir()):
        name = entry.stem if entry.suffix == ".py" else entry.name
        if entry.name.startswith(("_", ".")) or not name.isidentifier():
            continue
        if entry.is_dir() and not (entry / "__init__.py").is_file():
            continue
        extensions.append(f"{package}.{name}")

    return extensions


class Leyla(commands.AutoShardedBot):
    def __init__(self, **kwargs: Any) -> None:
        # discord.py требует обязательный command_prefix; команды по префиксу срабатывают на упоминание бота
        kwargs.setdefault("command_prefix", commands.when_mentioned)
        kwargs.setdefault("tree_cls", LeylaTree)
        super().__init__(**kwargs)
        self.log: Any = Logger()  # logg не типизирован

        self.config = Config()
        self.uptime = datetime.now()
        self.checks = LeylaTasks(self)
        self.embeds = Embeds(0xA8A6F0)
        self.ads = Ads(self)
        self.session: aiohttp.ClientSession | None = None
        self.ignore_cogs = ["markov", "reaction_translator"]

    async def setup_hook(self) -> None:
        self.session = aiohttp.ClientSession()

        cogs_dir = Path(__file__).parent.parent / "cogs"
        for folder in sorted(cogs_dir.iterdir()):
            for cog in find_extensions(f"leyla.cogs.{folder.name}", folder):
                if cog.split(".")[-1] not in self.ignore_cogs:
                    try:
                        await self.load_extension(cog)
                        self.log.info(f"{cog} loaded!")
                    except Exception as e:
                        self.log.error(f"{folder}.{cog} fucked up by Hueila: {e}")

        ui.set_ad_source(lambda: self.ads.banner)
        self.before_invoke(self.prepare_command_ad)
        self.ads.start()

        await self.tree.sync()

        with suppress(discord.HTTPException):
            await self.tree.sync(guild=DEV_GUILD)

    def http_session(self) -> aiohttp.ClientSession:
        """HTTP-сессия бота (создаётся в setup_hook — команды всегда бегут позже)."""
        assert self.session is not None, "session ещё не создан (setup_hook не отработал)"
        return self.session

    async def close(self) -> None:
        await self.ads.stop()
        if self.session is not None:
            await self.session.close()
        await super().close()

    async def prepare_command_ad(self, ctx: commands.Context[Any]) -> None:
        name = ctx.command.qualified_name if ctx.command is not None else "unknown"
        await self.ads.prepare_command(
            chat_id=ctx.channel.id,
            user_id=ctx.author.id,
            request=ctx.message.content,
            tool=name,
        )

    def __getitem__(self, item: str) -> commands.Command[Any, Any, Any] | None:
        return self.get_command(item)

    def __delitem__(self, item: str) -> commands.Command[Any, Any, Any] | None:
        return self.remove_command(item)

    async def on_socket_raw_receive(self, data: Any) -> None:
        # публичного аналога _from_json в discord.py нет
        payload = discord.utils._from_json(data)  # pyright: ignore[reportPrivateUsage]
        self.dispatch("socket_response", payload)

    async def on_ready(self) -> None:
        await self.checks.start_tasks()
