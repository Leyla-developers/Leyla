import sys
from typing import Any

from discord.gateway import DiscordWebSocket


async def leyla_mobile_identify(self: DiscordWebSocket) -> None:
    """Копия DiscordWebSocket.identify из discord.py, но с клиентом Discord Android (мобильный статус)."""
    payload: dict[str, Any] = {
        "op": self.IDENTIFY,
        "d": {
            "token": self.token,
            "properties": {
                "os": sys.platform,
                "browser": "Discord Android",
                "device": "Discord Android",
            },
            "compress": True,
            "large_threshold": 250,
        },
    }

    if self.shard_id is not None and self.shard_count is not None:
        payload["d"]["shard"] = [self.shard_id, self.shard_count]

    # Приватные атрибуты discord.py — копия оригинального identify.
    state = self._connection  # pyright: ignore[reportPrivateUsage]

    if state._activity is not None or state._status is not None:  # pyright: ignore[reportPrivateUsage]
        payload["d"]["presence"] = {
            "status": state._status,  # pyright: ignore[reportPrivateUsage]
            "game": state._activity,  # pyright: ignore[reportPrivateUsage]
            "since": 0,
            "afk": False,
        }

    # В discord.py 2.7 `_intents` уже аннотирован как Intents, но проверка оставлена
    # как в оригинальном identify (на случай None в рантайме).
    if state._intents is not None:  # pyright: ignore[reportPrivateUsage, reportUnnecessaryComparison]
        payload["d"]["intents"] = state._intents.value  # pyright: ignore[reportPrivateUsage]

    await self.call_hooks(
        "before_identify",
        self.shard_id,
        initial=self._initial_identify,  # pyright: ignore[reportPrivateUsage]
    )
    await self.send_as_json(payload)
