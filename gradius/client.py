"""Синхронный (:class:`Gradius`) и асинхронный (:class:`AsyncGradius`) клиенты.

Методы сгруппированы по разделам API:

* ``client.dialogue``   — ``POST /v1/native/dialogue_model/chat`` (нативная вставка в ответ чат-модели);
* ``client.generation`` — ``POST /v1/native/generation_model/chat`` (баннер к результату генерации);
* ``client.utility``    — ``POST /v1/native/utility_service/chat`` (баннер в utility-сервисах и ботах);
* ``client.thinking``   — ``POST /v1/thinking/dialogue_model/chat`` (баннер в thinking-режиме).
"""

from __future__ import annotations

import asyncio
import time
from typing import Any, Mapping, Optional

import httpx

from . import _base
from ._base import NOT_GIVEN, RequestSpec, TimeoutTypes
from .errors import APIConnectionError
from .models import AdResponse, DialogueResponse

__all__ = ["Gradius", "AsyncGradius"]


class _ClientConfig:
    def __init__(
        self,
        api_key: Optional[str],
        base_url: Optional[str],
        timeout: TimeoutTypes,
        max_retries: int,
        default_headers: Optional[Mapping[str, str]],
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


# =========================================================================== #
# Синхронный клиент
# =========================================================================== #


class Gradius:
    """Синхронный клиент Gradius API v1.

    :param api_key: publisher API key; по умолчанию берётся из ``GRADIUS_API_KEY``.
    :param base_url: базовый URL; по умолчанию ``GRADIUS_BASE_URL`` или ``https://api.adlean.pro``.
    :param timeout: таймаут в секундах или ``httpx.Timeout`` (по умолчанию 10 с).
    :param max_retries: число повторов при сетевых ошибках/таймаутах (HTTP-ошибки и no-ad
        не повторяются). По умолчанию 0.
    :param default_headers: дополнительные заголовки для всех запросов.
    :param http_client: свой ``httpx.Client`` (например, с прокси). Заголовки и base_url
        клиента передаются в каждом запросе, поэтому клиент можно переиспользовать.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: TimeoutTypes = _base.DEFAULT_TIMEOUT,
        max_retries: int = 0,
        default_headers: Optional[Mapping[str, str]] = None,
        http_client: Optional[httpx.Client] = None,
    ) -> None:
        self._config = _ClientConfig(api_key, base_url, timeout, max_retries, default_headers)
        self._owns_client = http_client is None
        self._http = http_client or httpx.Client(timeout=self._config.timeout)

        self.dialogue = Dialogue(self)
        self.generation = Generation(self)
        self.utility = Utility(self)
        self.thinking = Thinking(self)

    # --- lifecycle --------------------------------------------------------
    def close(self) -> None:
        if self._owns_client:
            self._http.close()

    def __enter__(self) -> "Gradius":
        return self

    def __exit__(self, *exc: Any) -> None:
        self.close()

    def __repr__(self) -> str:
        return f"Gradius({self._config!r})"

    # --- transport --------------------------------------------------------
    def request(
        self,
        path: str,
        *,
        params: Optional[Mapping[str, str]] = None,
        json: Any = None,
        timeout: Any = NOT_GIVEN,
    ) -> Any:
        """Низкоуровневый POST-запрос; возвращает разобранный JSON без моделей."""
        spec = RequestSpec(path=path, params=dict(params or {}), json=json, parse=lambda d: d, timeout=timeout)
        return self._execute(spec)

    def _execute(self, spec: RequestSpec) -> Any:
        url = self._config.base_url + spec.path
        kwargs = _base.request_kwargs(spec)
        kwargs.setdefault("timeout", self._config.timeout)
        attempt = 0
        while True:
            try:
                response = self._http.post(url, headers=self._config.headers, **kwargs)
            except httpx.TransportError as exc:
                error: APIConnectionError = _base.wrap_transport_error(exc)
                if attempt < self._config.max_retries:
                    time.sleep(_base.backoff_delay(attempt))
                    attempt += 1
                    continue
                raise error from exc
            return _base.handle_response(response, spec.parse)


class Dialogue:
    """``POST /v1/native/dialogue_model/chat`` — нативная реклама в ответе чат-модели."""

    def __init__(self, client: Gradius) -> None:
        self._client = client

    def send(
        self,
        *,
        chat_id: str,
        user_id: str,
        role: str,
        text: str,
        lang: Optional[str] = _base.DEFAULT_LANG,
        model_version: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> DialogueResponse:
        """Отправить сообщение диалога (``role="user"`` или ``"assistant"``)."""
        return self._client._execute(
            _base.build_dialogue(
                chat_id=chat_id, user_id=user_id, role=role, text=text, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )

    def user_message(self, *, chat_id: str, user_id: str, text: str, **kwargs: Any) -> DialogueResponse:
        """Сообщение пользователя (сохраняет контекст; обычно возвращает ``[]``)."""
        return self.send(chat_id=chat_id, user_id=user_id, role="user", text=text, **kwargs)

    def assistant_message(self, *, chat_id: str, user_id: str, text: str, **kwargs: Any) -> DialogueResponse:
        """Готовый ответ модели — только он может вернуть рекламную вставку."""
        return self.send(chat_id=chat_id, user_id=user_id, role="assistant", text=text, **kwargs)


class Generation:
    """``POST /v1/native/generation_model/chat`` — баннер к результату генерации контента."""

    def __init__(self, client: Gradius) -> None:
        self._client = client

    def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        text: str,
        lang: Optional[str] = _base.DEFAULT_LANG,
        model_version: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return self._client._execute(
            _base.build_generation(
                chat_id=chat_id, user_id=user_id, text=text, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )


class Utility:
    """``POST /v1/native/utility_service/chat`` — баннер в utility-сервисах и групповых ботах."""

    def __init__(self, client: Gradius) -> None:
        self._client = client

    def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        user_text_request: Optional[str] = None,
        model_text_answer: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return self._client._execute(
            _base.build_utility(
                chat_id=chat_id, user_id=user_id, user_text_request=user_text_request,
                model_text_answer=model_text_answer, user_metadata=user_metadata, timeout=timeout,
            )
        )


class Thinking:
    """``POST /v1/thinking/dialogue_model/chat`` — баннер на время thinking-режима модели."""

    def __init__(self, client: Gradius) -> None:
        self._client = client

    def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        text: str,
        role: str = "user",
        lang: Optional[str] = _base.DEFAULT_LANG,
        model_version: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return self._client._execute(
            _base.build_thinking(
                chat_id=chat_id, user_id=user_id, text=text, role=role, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )


# =========================================================================== #
# Асинхронный клиент
# =========================================================================== #


class AsyncGradius:
    """Асинхронный клиент Gradius API v1 (на ``httpx.AsyncClient``).

    Параметры те же, что у :class:`Gradius`; ``http_client`` — ``httpx.AsyncClient``.
    Создавайте один экземпляр на приложение и закрывайте через ``await client.aclose()``
    или ``async with``.
    """

    def __init__(
        self,
        api_key: Optional[str] = None,
        *,
        base_url: Optional[str] = None,
        timeout: TimeoutTypes = _base.DEFAULT_TIMEOUT,
        max_retries: int = 0,
        default_headers: Optional[Mapping[str, str]] = None,
        http_client: Optional[httpx.AsyncClient] = None,
    ) -> None:
        self._config = _ClientConfig(api_key, base_url, timeout, max_retries, default_headers)
        self._owns_client = http_client is None
        self._http = http_client or httpx.AsyncClient(timeout=self._config.timeout)

        self.dialogue = AsyncDialogue(self)
        self.generation = AsyncGeneration(self)
        self.utility = AsyncUtility(self)
        self.thinking = AsyncThinking(self)

    async def aclose(self) -> None:
        if self._owns_client:
            await self._http.aclose()

    close = aclose

    async def __aenter__(self) -> "AsyncGradius":
        return self

    async def __aexit__(self, *exc: Any) -> None:
        await self.aclose()

    def __repr__(self) -> str:
        return f"AsyncGradius({self._config!r})"

    async def request(
        self,
        path: str,
        *,
        params: Optional[Mapping[str, str]] = None,
        json: Any = None,
        timeout: Any = NOT_GIVEN,
    ) -> Any:
        """Низкоуровневый POST-запрос; возвращает разобранный JSON без моделей."""
        spec = RequestSpec(path=path, params=dict(params or {}), json=json, parse=lambda d: d, timeout=timeout)
        return await self._execute(spec)

    async def _execute(self, spec: RequestSpec) -> Any:
        url = self._config.base_url + spec.path
        kwargs = _base.request_kwargs(spec)
        kwargs.setdefault("timeout", self._config.timeout)
        attempt = 0
        while True:
            try:
                response = await self._http.post(url, headers=self._config.headers, **kwargs)
            except httpx.TransportError as exc:
                error: APIConnectionError = _base.wrap_transport_error(exc)
                if attempt < self._config.max_retries:
                    await asyncio.sleep(_base.backoff_delay(attempt))
                    attempt += 1
                    continue
                raise error from exc
            return _base.handle_response(response, spec.parse)


class AsyncDialogue:
    """``POST /v1/native/dialogue_model/chat`` — нативная реклама в ответе чат-модели."""

    def __init__(self, client: AsyncGradius) -> None:
        self._client = client

    async def send(
        self,
        *,
        chat_id: str,
        user_id: str,
        role: str,
        text: str,
        lang: Optional[str] = _base.DEFAULT_LANG,
        model_version: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> DialogueResponse:
        return await self._client._execute(
            _base.build_dialogue(
                chat_id=chat_id, user_id=user_id, role=role, text=text, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )

    async def user_message(self, *, chat_id: str, user_id: str, text: str, **kwargs: Any) -> DialogueResponse:
        return await self.send(chat_id=chat_id, user_id=user_id, role="user", text=text, **kwargs)

    async def assistant_message(self, *, chat_id: str, user_id: str, text: str, **kwargs: Any) -> DialogueResponse:
        return await self.send(chat_id=chat_id, user_id=user_id, role="assistant", text=text, **kwargs)


class AsyncGeneration:
    """``POST /v1/native/generation_model/chat`` — баннер к результату генерации контента."""

    def __init__(self, client: AsyncGradius) -> None:
        self._client = client

    async def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        text: str,
        lang: Optional[str] = _base.DEFAULT_LANG,
        model_version: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return await self._client._execute(
            _base.build_generation(
                chat_id=chat_id, user_id=user_id, text=text, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )


class AsyncUtility:
    """``POST /v1/native/utility_service/chat`` — баннер в utility-сервисах и групповых ботах."""

    def __init__(self, client: AsyncGradius) -> None:
        self._client = client

    async def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        user_text_request: Optional[str] = None,
        model_text_answer: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return await self._client._execute(
            _base.build_utility(
                chat_id=chat_id, user_id=user_id, user_text_request=user_text_request,
                model_text_answer=model_text_answer, user_metadata=user_metadata, timeout=timeout,
            )
        )


class AsyncThinking:
    """``POST /v1/thinking/dialogue_model/chat`` — баннер на время thinking-режима модели."""

    def __init__(self, client: AsyncGradius) -> None:
        self._client = client

    async def get_ad(
        self,
        *,
        chat_id: str,
        user_id: str,
        text: str,
        role: str = "user",
        lang: Optional[str] = _base.DEFAULT_LANG,
        model_version: Optional[str] = None,
        user_metadata: Optional[Mapping[str, Any]] = None,
        timeout: Any = NOT_GIVEN,
    ) -> AdResponse:
        return await self._client._execute(
            _base.build_thinking(
                chat_id=chat_id, user_id=user_id, text=text, role=role, lang=lang,
                model_version=model_version, user_metadata=user_metadata, timeout=timeout,
            )
        )
