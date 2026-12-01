"""Общая логика асинхронного клиента: конфиг, сборка запросов, разбор ответов."""

from __future__ import annotations

import asyncio
import os
import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

import aiohttp

from ._version import __version__
from .errors import (
    APIConnectionError,
    APITimeoutError,
    GradiusConfigError,
    InvalidResponseError,
    error_from_response,
)
from .models import AdResponse, DialogueResponse

DEFAULT_BASE_URL = "https://api.adlean.pro"
DEFAULT_TIMEOUT = 10.0
DEFAULT_LANG = "ru"
API_KEY_ENV = "GRADIUS_API_KEY"
BASE_URL_ENV = "GRADIUS_BASE_URL"

DIALOGUE_PATH = "/v1/native/dialogue_model/chat"
GENERATION_PATH = "/v1/native/generation_model/chat"
UTILITY_PATH = "/v1/native/utility_service/chat"
THINKING_PATH = "/v1/thinking/dialogue_model/chat"

TimeoutTypes = float | int | aiohttp.ClientTimeout | None

_LANG_RE = re.compile(r"^[A-Za-z]{2}$")
_ROLES = ("user", "assistant")


class _NotGiven:
    def __repr__(self) -> str:  # pragma: no cover
        return "NOT_GIVEN"


NOT_GIVEN: Any = _NotGiven()


@dataclass(frozen=True)
class RequestSpec:
    """Описание одного вызова API."""

    path: str
    params: dict[str, str]
    json: dict[str, Any] | None
    parse: Callable[[Any], Any]
    timeout: Any = NOT_GIVEN


# --------------------------------------------------------------------------- #
# Валидация
# --------------------------------------------------------------------------- #


def _require_id(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} обязателен и должен быть непустой строкой")
    return value


def _check_lang(lang: str) -> str:
    if not _LANG_RE.match(lang):
        raise ValueError(f"lang должен быть ISO 639-1 кодом из двух букв, получено {lang!r}")
    return lang.lower()


def _check_role(role: str) -> str:
    if role not in _ROLES:
        raise ValueError(f"role должен быть 'user' или 'assistant', получено {role!r}")
    return role


def _base_params(chat_id: str, user_id: str) -> dict[str, str]:
    return {"chat_id": _require_id("chat_id", chat_id), "user_id": _require_id("user_id", user_id)}


def _metadata(user_metadata: Mapping[str, Any] | None) -> dict[str, Any]:
    if user_metadata is None:
        return {}
    return dict(user_metadata)


# --------------------------------------------------------------------------- #
# Сборщики запросов (по одному на endpoint)
# --------------------------------------------------------------------------- #


def build_dialogue(
    *,
    chat_id: str,
    user_id: str,
    role: str,
    text: str,
    lang: str | None,
    model_version: str | None,
    user_metadata: Mapping[str, Any] | None,
    timeout: Any,
) -> RequestSpec:
    params = _base_params(chat_id, user_id)
    params["role"] = _check_role(role)
    if lang is not None:
        params["lang"] = _check_lang(lang)
    if model_version is not None:
        params["model_version"] = model_version
    payload: dict[str, Any] = {"text": text}
    metadata = _metadata(user_metadata)
    if metadata:
        payload["user_metadata"] = metadata
    return RequestSpec(
        path=DIALOGUE_PATH,
        params=params,
        json=payload,
        parse=DialogueResponse.from_json,
        timeout=timeout,
    )


def build_generation(
    *,
    chat_id: str,
    user_id: str,
    text: str,
    lang: str | None,
    model_version: str | None,
    user_metadata: Mapping[str, Any] | None,
    timeout: Any,
) -> RequestSpec:
    params = _base_params(chat_id, user_id)
    if lang is not None:
        params["lang"] = _check_lang(lang)
    if model_version is not None:
        params["model_version"] = model_version
    payload: dict[str, Any] = {"text": text}
    metadata = _metadata(user_metadata)
    if metadata:
        payload["user_metadata"] = metadata
    return RequestSpec(
        path=GENERATION_PATH,
        params=params,
        json=payload,
        parse=AdResponse.from_json,
        timeout=timeout,
    )


def build_utility(
    *,
    chat_id: str,
    user_id: str,
    user_text_request: str | None,
    model_text_answer: str | None,
    user_metadata: Mapping[str, Any] | None,
    timeout: Any,
) -> RequestSpec:
    # Utility endpoint НЕ принимает model_version и lang — их нет в контракте.
    payload: dict[str, Any] = {}
    if user_text_request is not None:
        payload["user_text_request"] = user_text_request
    if model_text_answer is not None:
        payload["model_text_answer"] = model_text_answer
    metadata = _metadata(user_metadata)
    if metadata:
        payload["user_metadata"] = metadata
    return RequestSpec(
        path=UTILITY_PATH,
        params=_base_params(chat_id, user_id),
        json=payload or None,
        parse=AdResponse.from_json,
        timeout=timeout,
    )


def build_thinking(
    *,
    chat_id: str,
    user_id: str,
    text: str,
    role: str,
    lang: str | None,
    model_version: str | None,
    user_metadata: Mapping[str, Any] | None,
    timeout: Any,
) -> RequestSpec:
    params = _base_params(chat_id, user_id)
    params["role"] = _check_role(role)
    if lang is not None:
        params["lang"] = _check_lang(lang)
    if model_version is not None:
        params["model_version"] = model_version
    payload: dict[str, Any] = {"text": text}
    metadata = _metadata(user_metadata)
    if metadata:
        payload["user_metadata"] = metadata
    return RequestSpec(
        path=THINKING_PATH,
        params=params,
        json=payload,
        parse=AdResponse.from_json,
        timeout=timeout,
    )


# --------------------------------------------------------------------------- #
# Конфигурация клиента
# --------------------------------------------------------------------------- #


def resolve_api_key(api_key: str | None) -> str:
    key = api_key if api_key is not None else os.environ.get(API_KEY_ENV)
    if not key or not key.strip():
        raise GradiusConfigError(
            f"API-ключ не задан: передайте api_key или переменную окружения {API_KEY_ENV}"
        )
    return key


def resolve_base_url(base_url: str | None) -> str:
    url = base_url or os.environ.get(BASE_URL_ENV) or DEFAULT_BASE_URL
    return url.rstrip("/")


def to_timeout(timeout: TimeoutTypes) -> aiohttp.ClientTimeout:
    if isinstance(timeout, aiohttp.ClientTimeout):
        return timeout
    return aiohttp.ClientTimeout(total=timeout)


def default_headers(api_key: str, extra: Mapping[str, str] | None = None) -> dict[str, str]:
    headers = {
        "Auth": api_key,
        "User-Agent": f"gradius-python/{__version__}",
        "Accept": "application/json",
    }
    if extra:
        headers.update(dict(extra))
    return headers


def request_kwargs(spec: RequestSpec) -> dict[str, Any]:
    kwargs: dict[str, Any] = {"params": spec.params}
    if spec.json is not None:
        kwargs["json"] = spec.json
    if spec.timeout is not NOT_GIVEN:
        kwargs["timeout"] = to_timeout(spec.timeout)
    return kwargs


async def handle_response(response: aiohttp.ClientResponse, parse: Callable[[Any], Any]) -> Any:
    if response.status >= 400:
        raise await error_from_response(response)
    try:
        data = await response.json()
    except (ValueError, aiohttp.ContentTypeError) as exc:
        raise InvalidResponseError(
            f"Gradius вернул не-JSON ответ (HTTP {response.status})", response=response
        ) from exc
    try:
        return parse(data)
    except InvalidResponseError as exc:
        if exc.response is None:
            exc.response = response
        raise


def wrap_transport_error(exc: Exception) -> APIConnectionError:
    if isinstance(exc, (asyncio.TimeoutError, aiohttp.ServerTimeoutError)):
        return APITimeoutError(f"Таймаут запроса к Gradius: {exc!r}", request=_safe_request(exc))
    return APIConnectionError(f"Ошибка соединения с Gradius: {exc!r}", request=_safe_request(exc))


def _safe_request(exc: Exception) -> Any:
    return getattr(exc, "request_info", None)


def backoff_delay(attempt: int, base: float = 0.5, cap: float = 8.0) -> float:
    """Экспоненциальная задержка между повторами: 0.5, 1, 2, 4, 8 ... секунд."""
    return min(cap, base * (2 ** attempt))
