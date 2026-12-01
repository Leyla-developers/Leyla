"""Вспомогательные функции для работы с рекламными вставками."""

from __future__ import annotations

from typing import Any, Dict, Iterable, Mapping, Optional, Union

from .models import Placement, PlacementContent

__all__ = ["insert_native_ad", "sanitize_headers", "SENSITIVE_HEADERS"]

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


def insert_native_ad(answer: str, placement: Union[Placement, PlacementContent, Mapping[str, Any]]) -> str:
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
        inner = placement.get("content", placement)
        if isinstance(inner, Mapping):
            index, ad_text = inner.get("insert_index"), inner.get("content")
        else:
            index, ad_text = placement.get("insert_index"), inner

    if ad_text is None or index is None:
        raise ValueError("У вставки нет insert_index/content — это не native-text-ad?")
    index = max(0, min(int(index), len(answer)))
    return f"{answer[:index]} {ad_text} {answer[index:]}"


def sanitize_headers(
    headers: Union[Mapping[str, str], Iterable[tuple]],
    *,
    extra_blocked: Optional[Iterable[str]] = None,
) -> Dict[str, str]:
    """Отфильтровать заголовки входящего запроса браузера для ``user_metadata.headers``.

    Убирает Cookie, Authorization, Proxy-Authorization, Auth, API-ключи, токены
    и прочие секреты. Имена приводятся к нижнему регистру.
    """
    blocked = set(SENSITIVE_HEADERS)
    if extra_blocked:
        blocked.update(h.lower() for h in extra_blocked)

    items = headers.items() if isinstance(headers, Mapping) else headers
    result: Dict[str, str] = {}
    for name, value in items:
        key = str(name).lower()
        if key in blocked or any(marker in key for marker in _SENSITIVE_MARKERS):
            continue
        result[key] = str(value)
    return result
