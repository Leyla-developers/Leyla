"""Асинхронный клиент Gradius API v1 (aiohttp).

Методы сгруппированы по разделам API:

* ``client.dialogue``   — ``POST /v1/native/dialogue_model/chat`` (нативная вставка в ответ чат-модели);
* ``client.generation`` — ``POST /v1/native/generation_model/chat`` (баннер к результату генерации);
* ``client.utility``    — ``POST /v1/native/utility_service/chat`` (баннер в utility-сервисах и ботах);
* ``client.thinking``   — ``POST /v1/thinking/dialogue_model/chat`` (баннер в thinking-режиме).
"""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any

import aiohttp

from . import _base as _base  # pyright: ignore[reportPrivateUsage]
from ._base import NOT_GIVEN, RequestSpec, TimeoutTypes
from .errors import APIConnectionError
from .models import AdResponse, DialogueResponse


class _ClientConfig:
    def __init__(
        self,
        api_key: str | None,
        base_url: str | None,
        timeout: TimeoutTypes,
        max_retries: int,
        default_headers: Mapping[str, str] | None,
    ) -> None:
        if max_retries < 0:
            raise ValueError("max_retries не может быть отрицательным")
        self.api_key = _base.resolve_api_key(api_key)
        self.base_url = _base.resolve_base_url(base_url)
        self.timeout = _base.to_timeout(timeout)
        self.max_retries = max_retries
        self.headers = _base.default_headers(self.api_key, default_headers)

    def __repr__(self) -> str:
        # Никогда не показываем ключ целиком.
        return f"base_url={self.base_url!r}, api_key='***{self.api_key[-4:]}'"


class Gradius:
    """Асинхронный клиент Gradius API v1 (на ``aiohttp.ClientSession``).

    :param api_key: publisher API key; по умолчанию берётся из ``GRADIUS_API_KEY``.
    :param base_url: базовый URL; по умолчанию ``GRADIUS_BASE_URL`` или ``https://api.adlean.pro``.
    :param timeout: таймаут в секундах или ``aiohttp.ClientTimeout`` (по умолчанию 10 с).
    :param max_retries: число повторов при сетевых ошибках/таймаутах (HTTP-ошибки и no-ad
        не повторяются). По умолчанию 0.
    :param default_headers: дополнительные заголовки для всех запросов.
    :param session: своя ``aiohttp.ClientSession``. Сессия, созданная клиентом
        самостоятельно, закрывается в ``aclose``; внешняя — нет.

    Создавайте один экземпляр на приложение и закрывайте через ``await client.aclose()``
    или ``async with``.
    """

    def __init__(
        self,
        api_key: str | None = None,
        *,
        base_url: str | None = None,
        timeout: TimeoutTypes = _base.DEFAULT_TIMEOUT,
        max_retries: int = 0,
        default_headers: Mapping[str, str] | None = None,
        session: aiohttp.ClientSession | None = None,
    ) -> None:
        self._config = _ClientConfig(api_key, base_url, timeout, max_retries, default_headers)
        self._owns_session = session is None
        self._session: aiohttp.ClientSession | None = session

        self.dialogue = Dialogue(self)
        self.generation = Generation(self)
        self.utility = Utility(self)
        self.thinking = Thinking(self)

    # --- lifecycle --------------------------------------------------------

    def _http(self) -> aiohttp.ClientSession:
        """Сессия создаётся лениво — только внутри работающего event loop."""
        if self._session is None:
            self._session = aiohttp.ClientSession(timeout=self._config.timeout)
        return self._session

    async def aclose(self) -> None:
        if self._owns_session and self._session is not None:
            await self._session.close()
            self._session = None

    close = aclose

    async def __aenter__(self) -> Gradius:
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    def __repr__(self) -> str:
        return f"Gradius({self._config!r})"

    # --- transport --------------------------------------------------------

    async def request(
        self,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        json: Any = None,
        timeout: Any = NOT_GIVEN,
    ) -> Any:
        """Низкоуровневый POST-запрос; возвращает разобранный JSON без моделей."""
        spec = RequestSpec(path=path, params=dict(params or {}), json=json, parse=lambda d: d, timeout=timeout)
        return await self.execute(spec)

    async def execute(self, spec: RequestSpec) -> Any:
        url = self._config.base_url + spec.path
        kwargs = _base.request_kwargs(spec)
        kwargs.setdefault("timeout", self._config.timeout)
        attempt = 0
        while True:
            try:
                async with self._http().post(url, headers=self._config.headers, **kwargs) as response:
                    return await _base.handle_response(response, spec.parse)
            except (aiohttp.ClientError, asyncio.TimeoutError) as exc:
                error: APIConnectionError = _base.wrap_transport_error(exc)
                if attempt < self._config.max_retries:
                    await asyncio.sleep(_base.backoff_delay(attempt))
                    attempt += 1
                    continue
                raise error from exc


class Dialogue:
    """``POST /v1/native/dialogue_model/chat`` — нативная реклама в ответе чат-модели."""

    def __init__(self, client: Gradius) -> None:
        self.client = client

    async def send(
        self,
        *,
        chat_id: str,
        user_id: str,
        role: str,
        text: str,
        lang: str | None = _base.DEFAULT_LANG,
        model_version: str | None = None,
        user_metadata: Mapping[str, Any] | None = None,
        timeout: Any = NOT_GIVEN,
    ) -> DialogueResponse:
        return await self.client.execute(
            _base.build_dialogue(
                chat_id=chat_id, user_id=user_id, role=role, text=text, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )

    async def user_message(self, *, chat_id: str, user_id: str, text: str, **kwargs: Any) -> DialogueResponse:
        return await self.send(chat_id=chat_id, user_id=user_id, role="user", text=text, **kwargs)

    async def assistant_message(self, *, chat_id: str, user_id: str, text: str, **kwargs: Any) -> DialogueResponse:
        return await self.send(chat_id=chat_id, user_id=user_id, role="assistant", text=text, **kwargs)


class Generation:
    """``POST /v1/native/generation_model/chat`` — баннер к результату генерации контента."""

    def __init__(self, client: Gradius) -> None:
        self.client = client

    async def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        text: str,
        lang: str | None = _base.DEFAULT_LANG,
        model_version: str | None = None,
        user_metadata: Mapping[str, Any] | None = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return await self.client.execute(
            _base.build_generation(
                chat_id=chat_id, user_id=user_id, text=text, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )


class Utility:
    """``POST /v1/native/utility_service/chat`` — баннер в utility-сервисах и групповых ботах."""

    def __init__(self, client: Gradius) -> None:
        self.client = client

    async def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        user_text_request: str | None = None,
        model_text_answer: str | None = None,
        user_metadata: Mapping[str, Any] | None = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return await self.client.execute(
            _base.build_utility(
                chat_id=chat_id, user_id=user_id, user_text_request=user_text_request,
                model_text_answer=model_text_answer, user_metadata=user_metadata, timeout=timeout,
            )
        )


class Thinking:
    """``POST /v1/thinking/dialogue_model/chat`` — баннер на время thinking-режима модели."""

    def __init__(self, client: Gradius) -> None:
        self.client = client

    async def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        text: str,
        role: str = "user",
        lang: str | None = _base.DEFAULT_LANG,
        model_version: str | None = None,
        user_metadata: Mapping[str, Any] | None = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return await self.client.execute(
            _base.build_thinking(
                chat_id=chat_id, user_id=user_id, text=text, role=role, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )
