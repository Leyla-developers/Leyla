"""Иерархия исключений клиента Gradius.

GradiusError
├── GradiusConfigError          — неверная конфигурация клиента (нет ключа и т.п.)
├── APIConnectionError          — сетевая ошибка, ответа от сервера нет
│   └── APITimeoutError         — истёк таймаут
├── InvalidResponseError        — сервер вернул не-JSON или неожиданную структуру
└── APIStatusError              — сервер ответил HTTP 4xx/5xx
    ├── AuthenticationError     — 401: ключ отсутствует или не найден
    ├── BadRequestError         — прочие 4xx (контракт query/body нарушен)
    │   ├── PermissionDeniedError  — 403
    │   ├── NotFoundError          — 404
    │   ├── UnprocessableEntityError — 422
    │   └── RateLimitError         — 429
    └── ServerError             — 5xx

Важно: отсутствие рекламы (no-ad) — НЕ ошибка, исключение для него не бросается.
"""

from __future__ import annotations

from typing import Any, Optional

import httpx

__all__ = [
    "GradiusError",
    "GradiusConfigError",
    "APIConnectionError",
    "APITimeoutError",
    "InvalidResponseError",
    "APIStatusError",
    "AuthenticationError",
    "BadRequestError",
    "PermissionDeniedError",
    "NotFoundError",
    "UnprocessableEntityError",
    "RateLimitError",
    "ServerError",
]


class GradiusError(Exception):
    """Базовое исключение библиотеки."""


class GradiusConfigError(GradiusError):
    """Клиент сконфигурирован неверно (например, не задан API-ключ)."""


class APIConnectionError(GradiusError):
    """Не удалось получить ответ от API (сеть, DNS, TLS и т.п.)."""

    def __init__(self, message: str, *, request: Optional[httpx.Request] = None) -> None:
        super().__init__(message)
        self.request = request


class APITimeoutError(APIConnectionError):
    """Истёк таймаут запроса."""


class InvalidResponseError(GradiusError):
    """Ответ API не удалось разобрать (не JSON или неожиданная структура)."""

    def __init__(self, message: str, *, response: Optional[httpx.Response] = None) -> None:
        super().__init__(message)
        self.response = response


class APIStatusError(GradiusError):
    """API вернул HTTP-статус >= 400."""

    def __init__(self, message: str, *, response: httpx.Response, body: Any = None) -> None:
        super().__init__(message)
        self.response = response
        self.status_code = response.status_code
        self.body = body

    @property
    def request_id(self) -> Optional[str]:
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


def error_from_response(response: httpx.Response) -> APIStatusError:
    """Построить подходящее исключение по HTTP-ответу."""
    try:
        body: Any = response.json()
    except ValueError:
        body = response.text or None

    detail = None
    if isinstance(body, dict):
        detail = body.get("detail") or body.get("message") or body.get("error")
    elif isinstance(body, str):
        detail = body[:500]

    message = f"Gradius API error {response.status_code}"
    if detail:
        message += f": {detail}"

    status = response.status_code
    if status in _STATUS_MAP:
        cls = _STATUS_MAP[status]
    elif status >= 500:
        cls = ServerError
    elif status >= 400:
        cls = BadRequestError
    else:  # pragma: no cover - вызывается только для >= 400
        cls = APIStatusError
    return cls(message, response=response, body=body)
