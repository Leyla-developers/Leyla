from __future__ import annotations

import asyncio
import logging
from contextvars import ContextVar
from dataclasses import dataclass
from os import environ
from typing import Any

from gradius import AdResponse, AuthenticationError, Gradius, GradiusError

log = logging.getLogger(__name__)

REFRESH_SECONDS = 600
COMMAND_TIMEOUT = 1.5
REQUEST_LIMIT = 500


@dataclass(frozen=True)
class Banner:
    content: str
    cta_text: str | None = None
    cta_link: str | None = None

    @classmethod
    def from_response(cls, response: AdResponse) -> Banner | None:
        if not response.have_ads or not isinstance(response.content, str):
            return None
        return cls(content=response.content, cta_text=response.cta_text, cta_link=response.cta_link)


class _Unset:
    pass


_UNSET = _Unset()
_command_banner: ContextVar[Banner | _Unset | None] = ContextVar("command_banner", default=_UNSET)


class Ads:
    def __init__(self, bot: Any) -> None:
        self._bot = bot
        self._client: Gradius | None = None
        self._task: asyncio.Task[None] | None = None
        self._banner: Banner | None = None

    @property
    def banner(self) -> Banner | None:
        current = _command_banner.get()
        if isinstance(current, _Unset):
            return self._banner
        return current

    def start(self) -> None:
        token = environ.get("GRADIUS_TOKEN")
        if not token:
            log.info("GRADIUS_TOKEN не задан — реклама отключена")
            return

        self._client = Gradius(token, max_retries=1)
        self._task = asyncio.create_task(self._loop(), name="gradius-ads")

    async def stop(self) -> None:
        if self._task is not None:
            self._task.cancel()
        if self._client is not None:
            await self._client.aclose()

    async def prepare_command(self, *, chat_id: int, user_id: int, request: str, tool: str) -> None:
        if self._client is None:
            return

        try:
            response = await self._client.utility.get_ad(
                chat_id=str(chat_id),
                user_id=str(user_id),
                user_text_request=request[:REQUEST_LIMIT] or None,
                user_metadata={"platform": "discord", "tool": tool},
                timeout=COMMAND_TIMEOUT,
            )
        except AuthenticationError:
            log.error("Gradius: неверный GRADIUS_TOKEN")
            return
        except GradiusError as exc:
            log.warning("Gradius недоступен для команды %s: %s", tool, exc)
            return

        _command_banner.set(Banner.from_response(response))

    async def _loop(self) -> None:
        while True:
            try:
                await self._refresh()
            except Exception:
                log.exception("не удалось обновить рекламный баннер")
            await asyncio.sleep(REFRESH_SECONDS)

    async def _refresh(self) -> None:
        if self._client is None:
            return

        user = self._bot.user
        user_id = str(user.id) if user is not None else "leyla"
        response = await self._client.utility.get_ad(chat_id="leyla", user_id=user_id)
        self._banner = Banner.from_response(response)
