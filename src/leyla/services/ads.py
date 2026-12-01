"""Реклама Gradius: фоновое обновление баннера и кэш для синхронного ``message()``.

Бот запрашивает баннер у utility-endpoint'а Gradius API и держит его в кэше;
``leyla.tools.ui`` читает кэш при сборке каждого сообщения. Нет токена,
нет сети или no-ad — сообщениях просто без рекламного блока.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from os import environ
from typing import Any

from gradius import Gradius

log = logging.getLogger(__name__)

#: Как часто обновляется баннер (секунды).
REFRESH_SECONDS = 600


@dataclass(frozen=True)
class Banner:
    """Текущий рекламный блок: текст и кнопка-переход (если реклама их вернула)."""

    content: str
    cta_text: str | None = None
    cta_link: str | None = None


class Ads:
    """Кэш рекламного баннера Gradius.

    ``banner`` — синхронное свойство для ``message()``; обновление — фоновой
    задачей ``start()``. Один общий баннер на все сообщения бота.
    """

    def __init__(self, bot: Any) -> None:
        self._bot = bot
        self._client: Gradius | None = None
        self._task: asyncio.Task[None] | None = None
        self._banner: Banner | None = None

    @property
    def banner(self) -> Banner | None:
        return self._banner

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

        if response and isinstance(response.content, str):
            self._banner = Banner(
                content=response.content,
                cta_text=response.cta_text,
                cta_link=response.cta_link,
            )
        else:
            self._banner = None
