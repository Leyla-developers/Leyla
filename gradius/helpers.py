"""Вспомогательные функции для работы с рекламными вставками."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, cast

from .models import Placement, PlacementContent

__all__ = ["SENSITIVE_HEADERS", "insert_native_ad", "sanitize_headers"]

#: Заголовки, которые нельзя пересылать в ``user_metadata.headers``
#: (см. раздел «Баннерная реклама» документации).
SENSITIVE_HEADERS = frozenset(
    {
        "cookie",
        "set-cookie",
        "authorization",
        "proxy-authorization",
        "auth",
        "x-api-key",
        "api-key",
        "x-auth-token",
        "x-access-token",
        "x-csrf-token",
        "x-xsrf-token",
    }
)

_SENSITIVE_MARKERS = ("token", "secret", "api-key", "apikey", "password", "session")


def insert_native_ad(answer: str, placement: Placement | PlacementContent | Mapping[str, Any]) -> str:
    """Вставить markdown-рекламу в ответ модели по ``insert_index``.

    Повторяет эталонную реализацию из документации:
    ``f"{answer[:i]} {ad} {answer[i:]}"``.

    ``placement`` может быть :class:`Placement`, :class:`PlacementContent`
    или «сырым» dict из ответа API (как элемент массива, так и его ``content``).
    """
    if isinstance(placement, Placement):
        content = placement.content
        index, ad_text = content.insert_index, content.content
    elif isinstance(placement, PlacementContent):
        index, ad_text = placement.insert_index, placement.content
    else:
        raw = placement
        inner = raw.get("content", raw)
        if isinstance(inner, Mapping):
            inner_map = cast("Mapping[str, Any]", inner)
            index, ad_text = inner_map.get("insert_index"), inner_map.get("content")
        else:
            index, ad_text = raw.get("insert_index"), inner

    if ad_text is None or index is None:
        raise ValueError("У вставки нет insert_index/content — это не native-text-ad?")
    index = max(0, min(int(index), len(answer)))
    return f"{answer[:index]} {ad_text} {answer[index:]}"


def sanitize_headers(
    headers: Mapping[str, str] | Iterable[tuple[str, str]],
    *,
    extra_blocked: Iterable[str] | None = None,
) -> dict[str, str]:
    """Отфильтровать заголовки входящего запроса браузера для ``user_metadata.headers``.

    Убирает Cookie, Authorization, Proxy-Authorization, Auth, API-ключи, токены
    и прочие секреты. Имена приводятся к нижнему регистру.
    """
    blocked = set(SENSITIVE_HEADERS)
    if extra_blocked:
        blocked.update(h.lower() for h in extra_blocked)

    if isinstance(headers, Mapping):
        source = cast("Mapping[str, str]", headers)
        pairs = list(source.items())
    else:
        pairs = list(headers)
    result: dict[str, str] = {}
    for name, value in pairs:
        key = str(name).lower()
        if key in blocked or any(marker in key for marker in _SENSITIVE_MARKERS):
            continue
        result[key] = str(value)
    return result
