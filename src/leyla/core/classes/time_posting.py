import asyncio
import random
from contextlib import suppress
from typing import Any, cast

from aiohttp import ClientSession
from discord import Webhook

from leyla.tools.ui import message

_NSFW_CATEGORIES = [
    "ass", "anal", "bdsm",
    "classic", "cum", "creampie",
    "manga", "femdom", "hentai",
    "incest", "masturbation",
    "public", "ero", "orgy",
    "elves", "yuri", "pantsu",
    "pussy", "glasses", "cuckold",
    "blowjob", "boobjob", "handjob",
    "footjob", "boobs", "thighs",
    "ahegao", "uniform", "gangbang",
    "tentacles", "gif", "nsfwNeko",
    "nsfwMobileWallpaper", "zettaiRyouiki",
]


class LeylaTasks:
    def __init__(self, bot: Any) -> None:
        self.bot = bot
        self._task: asyncio.Task[None] | None = None

    async def nsfw(self) -> None:
        nsfw = self.bot.config.db.guilds.nsfw

        async for document in nsfw.find():
            try:
                hook_url = document.get("hook")
                if not isinstance(hook_url, str):
                    continue

                with suppress(Exception):
                    async with ClientSession() as session:
                        hook = Webhook.from_url(url=hook_url, session=session)
                        if hook.channel is not None and hook.channel.is_nsfw():
                            async with session.get(f"https://hmtai.hatsunia.cfd/nsfw/{random.choice(_NSFW_CATEGORIES)}") as response:
                                payload = cast("dict[str, str]", await response.json())
                                await hook.send(view=message(payload["url"]))

            except AttributeError:
                await nsfw.delete_one({"_id": document["_id"]})

    async def _loop(self) -> None:
        while True:
            await self.nsfw()
            await asyncio.sleep(30)

    def start(self) -> None:
        if self._task is None:
            self._task = asyncio.create_task(self._loop(), name="leyla-tasks")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
            self._task = None
