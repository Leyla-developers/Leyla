"""Общая логика синхронного и асинхронного клиентов: конфиг, сборка запросов, разбор ответов."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, Mapping, Optional, Union

import httpx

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

TimeoutTypes = Union[float, int, httpx.Timeout, None]

_LANG_RE = re.compile(r"^[A-Za-z]{2}$")
_ROLES = ("user", "assistant")


class _NotGiven:
    def __repr__(self) -> str:  # pragma: no cover
        return "NOT_GIVEN"


NOT_GIVEN: Any = _NotGiven()


@dataclass(frozen=True)
class RequestSpec:
    """Описание одного вызова API — общее для sync и async клиентов."""

    path: str
    params: Dict[str, str]
    json: Dict[str, Any]
    parse: Callable[[Any], Any]
    timeout: Any = NOT_GIVEN


# --------------------------------------------------------------------------- #
# Валидация
# --------------------------------------------------------------------------- #


def _require_id(name: str, value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{name} обязателен и должен быть непустой строкой")
    return value


def _check_lang(lang: Optional[str]) -> Optional[str]:
    if lang is None:
        return None
    if not _LANG_RE.match(lang):
        raise ValueError(f"lang должен быть двубуквенным кодом языка (например 'ru'), получено {lang!r}")
    return lang.lower()


def _check_role(role: str) -> str:
    if role not in _ROLES:
        raise ValueError(f"role должен быть 'user' или 'assistant', получено {role!r}")
    return role


def _base_params(chat_id: str, user_id: str) -> Dict[str, str]:
    return {"chat_id": _require_id("chat_id", chat_id), "user_id": _require_id("user_id", user_id)}


def _metadata(user_metadata: Optional[Mapping[str, Any]]) -> Dict[str, Any]:
    if user_metadata is None:
        return {}
    if not isinstance(user_metadata, Mapping):
        raise TypeError("user_metadata должен быть dict (JSON-объектом)")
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
    lang: Optional[str] = DEFAULT_LANG,
    model_version: Optional[str] = None,
    user_metadata: Optional[Mapping[str, Any]] = None,
    timeout: Any = NOT_GIVEN,
) -> RequestSpec:
    params = _base_params(chat_id, user_id)
    params["role"] = _check_role(role)
    lang = _check_lang(lang)
    if lang:
        params["lang"] = lang
    if model_version:
        params["model_version"] = model_version
    if not isinstance(text, str):
        raise TypeError("text должен быть строкой")
    return RequestSpec(
        path=DIALOGUE_PATH,
        params=params,
        json={"text": text, "user_metadata": _metadata(user_metadata)},
        parse=DialogueResponse.from_json,
        timeout=timeout,
    )


def build_generation(
    *,
    chat_id: str,
    user_id: str,
    text: str,
    lang: Optional[str] = DEFAULT_LANG,
    model_version: Optional[str] = None,
    user_metadata: Optional[Mapping[str, Any]] = None,
    timeout: Any = NOT_GIVEN,
) -> RequestSpec:
    params = _base_params(chat_id, user_id)
    lang = _check_lang(lang)
    if lang:
        params["lang"] = lang
    if model_version:
        params["model_version"] = model_version
    if not isinstance(text, str):
        raise TypeError("text должен быть строкой")
    return RequestSpec(
        path=GENERATION_PATH,
        params=params,
        json={"text": text, "user_metadata": _metadata(user_metadata)},
        parse=AdResponse.from_json,
        timeout=timeout,
    )


def build_utility(
    *,
    chat_id: str,
    user_id: str,
    user_text_request: Optional[str] = None,
    model_text_answer: Optional[str] = None,
    user_metadata: Optional[Mapping[str, Any]] = None,
    timeout: Any = NOT_GIVEN,
) -> RequestSpec:
    # Utility endpoint НЕ принимает model_version и lang — их нет в контракте.
    return RequestSpec(
        path=UTILITY_PATH,
        params=_base_params(chat_id, user_id),
        json={
            "user_metadata": _metadata(user_metadata),
            "user_text_request": user_text_request,
            "model_text_answer": model_text_answer,
        },
        parse=AdResponse.from_json,
        timeout=timeout,
    )


def build_thinking(
    *,
    chat_id: str,
    user_id: str,
    text: str,
    role: str = "user",
    lang: Optional[str] = DEFAULT_LANG,
    model_version: Optional[str] = None,
    user_metadata: Optional[Mapping[str, Any]] = None,
    timeout: Any = NOT_GIVEN,
) -> RequestSpec:
    params = _base_params(chat_id, user_id)
    params["role"] = _check_role(role)
    lang = _check_lang(lang)
    if lang:
        params["lang"] = lang
    if model_version:
        params["model_version"] = model_version
    if not isinstance(text, str):
        raise TypeError("text должен быть строкой")
    return RequestSpec(
        path=THINKING_PATH,
        params=params,
        json={"text": text, "user_metadata": _metadata(user_metadata)},
        parse=AdResponse.from_json,
        timeout=timeout,
    )


# --------------------------------------------------------------------------- #
# Конфигурация клиента
# --------------------------------------------------------------------------- #


def resolve_api_key(api_key: Optional[str]) -> str:
    key = api_key if api_key is not None else os.environ.get(API_KEY_ENV)
    if not key:
        raise GradiusConfigError(
            f"Не задан API-ключ: передайте api_key=... или установите переменную окружения {API_KEY_ENV}"
        )
    return key


def resolve_base_url(base_url: Optional[str]) -> str:
    url = base_url or os.environ.get(BASE_URL_ENV) or DEFAULT_BASE_URL
    return url.rstrip("/")


def to_timeout(timeout: TimeoutTypes) -> httpx.Timeout:
    if isinstance(timeout, httpx.Timeout):
        return timeout
    return httpx.Timeout(timeout)


def default_headers(api_key: str, extra: Optional[Mapping[str, str]] = None) -> Dict[str, str]:
    headers = {
        "Auth": api_key,
        "Accept": "application/json",
        "Content-Type": "application/json",
        "User-Agent": f"gradius-py/{__version__}",
    }
    if extra:
        headers.update(extra)
    return headers


def request_kwargs(spec: RequestSpec) -> Dict[str, Any]:
    kwargs: Dict[str, Any] = {"params": spec.params, "json": spec.json}
    if spec.timeout is not NOT_GIVEN:
        kwargs["timeout"] = to_timeout(spec.timeout)
    return kwargs


def handle_response(response: httpx.Response, parse: Callable[[Any], Any]) -> Any:
    if response.status_code >= 400:
        raise error_from_response(response)
    try:
        data = response.json()
    except ValueError as exc:
        raise InvalidResponseError(
            f"Gradius вернул не-JSON ответ (HTTP {response.status_code})", response=response
        ) from exc
    try:
        return parse(data)
    except InvalidResponseError as exc:
        if exc.response is None:
            exc.response = response
        raise


def wrap_transport_error(exc: httpx.TransportError) -> APIConnectionError:
    if isinstance(exc, httpx.TimeoutException):
        return APITimeoutError(f"Таймаут запроса к Gradius: {exc!r}", request=_safe_request(exc))
    return APIConnectionError(f"Ошибка соединения с Gradius: {exc!r}", request=_safe_request(exc))


def _safe_request(exc: httpx.TransportError) -> Optional[httpx.Request]:
    try:
        return exc.request
    except RuntimeError:
        return None


def backoff_delay(attempt: int, base: float = 0.5, cap: float = 8.0) -> float:
    """Экспоненциальная задержка между повторами: 0.5, 1, 2, 4, 8 ... секунд."""
    return min(cap, base * (2 ** attempt))
