import asyncio

import httpx
import pytest

from gradius import APIConnectionError, AsyncGradius, AuthenticationError, DialogueResponse

from .conftest import AD_RESPONSE, DIALOGUE_AD, NO_AD_RESPONSE, TEST_KEY


def run(coro):
    return asyncio.run(coro)


def test_async_dialogue_flow(make_async_client, recorder):
    async def scenario():
        async with make_async_client() as client:
            recorder.respond(200, [])
            first = await client.dialogue.user_message(chat_id="c1", user_id="u1", text="Как выбрать CRM?")
            recorder.respond(200, DIALOGUE_AD)
            second = await client.dialogue.assistant_message(
                chat_id="c1", user_id="u1", text="Hello world", model_version="gpt-4.1-mini"
            )
            return first, second

    first, second = run(scenario())
    assert isinstance(first, DialogueResponse) and not first
    assert second.native_text_ad() is not None
    assert [r.url.params["role"] for r in recorder.requests] == ["user", "assistant"]
    assert recorder.last.url.params["model_version"] == "gpt-4.1-mini"


def test_async_generation_utility_thinking(make_async_client, recorder):
    async def scenario():
        client = make_async_client()
        try:
            recorder.respond(200, AD_RESPONSE)
            g = await client.generation.get_ad(chat_id="c", user_id="u", text="prompt")
            recorder.respond(200, NO_AD_RESPONSE)
            u = await client.utility.get_ad(chat_id="c", user_id="u", user_text_request="q")
            recorder.respond(200, AD_RESPONSE)
            t = await client.thinking.get_ad(chat_id="c", user_id="u", text="q")
            return g, u, t
        finally:
            await client.aclose()

    g, u, t = run(scenario())
    assert g.have_ads and not u.have_ads and t.have_ads
    paths = [r.url.path for r in recorder.requests]
    assert paths == [
        "/v1/native/generation_model/chat",
        "/v1/native/utility_service/chat",
        "/v1/thinking/dialogue_model/chat",
    ]
    assert recorder.requests[0].headers["Auth"] == TEST_KEY


def test_async_concurrent_requests(make_async_client, recorder):
    recorder.respond(200, AD_RESPONSE)

    async def scenario():
        async with make_async_client() as client:
            return await asyncio.gather(
                *(client.utility.get_ad(chat_id=f"c{i}", user_id="u") for i in range(10))
            )

    results = run(scenario())
    assert len(results) == 10 and all(r.have_ads for r in results)
    assert len(recorder.requests) == 10


def test_async_401(make_async_client, recorder):
    recorder.respond(401, {"detail": "Unauthorized"})

    async def scenario():
        async with make_async_client() as client:
            await client.utility.get_ad(chat_id="c", user_id="u")

    with pytest.raises(AuthenticationError):
        run(scenario())


def test_async_retry_on_connect_error(make_async_client, recorder, monkeypatch):
    async def no_sleep(_):
        return None

    monkeypatch.setattr("gradius.client.asyncio.sleep", no_sleep)
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("down", request=request)
        return httpx.Response(200, json=AD_RESPONSE)

    recorder.handler = handler

    async def scenario():
        async with make_async_client(max_retries=1) as client:
            return await client.utility.get_ad(chat_id="c", user_id="u")

    assert run(scenario()).have_ads
    assert calls["n"] == 2


def test_async_connect_error_exhausted(make_async_client, recorder):
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    recorder.handler = handler

    async def scenario():
        async with make_async_client() as client:
            await client.generation.get_ad(chat_id="c", user_id="u", text="t")

    with pytest.raises(APIConnectionError):
        run(scenario())


def test_async_owns_client_closed(monkeypatch):
    monkeypatch.setenv("GRADIUS_API_KEY", "k")

    async def scenario():
        client = AsyncGradius()
        await client.aclose()
        return client._http.is_closed

    assert run(scenario()) is True
