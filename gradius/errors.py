"""Иерархия исключений клиента Gradius."""

from __future__ import annotations

from typing import Any, cast

import aiohttp

__all__ = [
    "APIConnectionError",
    "APIStatusError",
    "APITimeoutError",
    "AuthenticationError",
    "BadRequestError",
    "GradiusConfigError",
    "GradiusError",
    "InvalidResponseError",
    "NotFoundError",
    "PermissionDeniedError",
    "RateLimitError",
    "ServerError",
    "UnprocessableEntityError",
]


class GradiusError(Exception):
    """Базовое исключение библиотеки."""


class GradiusConfigError(GradiusError):
    """Клиент сконфигурирован неверно (например, не задан API-ключ)."""


class APIConnectionError(GradiusError):
    """Не удалось получить ответ от API (сеть, DNS, TLS и т.п.)."""

    def __init__(self, message: str, *, request: Any = None) -> None:
        super().__init__(message)
        self.request = request


class APITimeoutError(APIConnectionError):
    """Истёк таймаут запроса."""


class InvalidResponseError(GradiusError):
    """Ответ API не удалось разобрать (не JSON или неожиданная структура)."""

    def __init__(self, message: str, *, response: aiohttp.ClientResponse | None = None) -> None:
        super().__init__(message)
        self.response = response


class APIStatusError(GradiusError):
    """API вернул HTTP-статус >= 400."""

    def __init__(self, message: str, *, response: aiohttp.ClientResponse, body: Any = None) -> None:
        super().__init__(message)
        self.response = response
        self.status_code = response.status
        self.body = body

    @property
    def request_id(self) -> str | None:
        return self.response.headers.get("x-request-id")


class AuthenticationError(APIStatusError):
    """401 Unauthorized: header Auth отсутствует или ключ не найден."""


class BadRequestError(APIStatusError):
    """4xx (кроме 401): нарушен контракт query/body."""


class PermissionDeniedError(BadRequestError):
    """403 Forbidden."""


class NotFoundError(BadRequestError):
    """404 Not Found."""


class UnprocessableEntityError(BadRequestError):
    """422 Unprocessable Entity: ошибка валидации параметров."""


class RateLimitError(BadRequestError):
    """429 Too Many Requests."""


class ServerError(APIStatusError):
    """5xx: техническая ошибка на стороне Gradius."""


_STATUS_MAP = {
    401: AuthenticationError,
    403: PermissionDeniedError,
    404: NotFoundError,
    422: UnprocessableEntityError,
    429: RateLimitError,
}


async def error_from_response(response: aiohttp.ClientResponse) -> APIStatusError:
    """Построить подходящее исключение по HTTP-ответу."""
    try:
        body: Any = await response.json()
    except (ValueError, aiohttp.ContentTypeError):
        body = await response.text() or None

    detail = None
    if isinstance(body, dict):
        detail_map = cast("dict[str, Any]", body)
        detail = detail_map.get("detail") or detail_map.get("message") or detail_map.get("error")
    elif isinstance(body, str):
        detail = body[:500]

    message = f"Gradius API error {response.status}"
    if detail:
        message += f": {detail}"

    status = response.status
    if status in _STATUS_MAP:
        cls = _STATUS_MAP[status]
    elif status >= 500:
        cls = ServerError
    else:
        cls = BadRequestError
    return cls(message, response=response, body=body)
