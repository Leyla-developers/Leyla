import httpx
import pytest

import gradius
from gradius import (
    AdResponse,
    APIConnectionError,
    APITimeoutError,
    AuthenticationError,
    BadRequestError,
    DialogueResponse,
    Gradius,
    GradiusConfigError,
    InvalidResponseError,
    RateLimitError,
    ServerError,
    UnprocessableEntityError,
)

from .conftest import AD_RESPONSE, DIALOGUE_AD, NO_AD_RESPONSE, TEST_KEY


# --------------------------------------------------------------------------- #
# Конфигурация
# --------------------------------------------------------------------------- #


def test_api_key_from_env(monkeypatch):
    monkeypatch.setenv("GRADIUS_API_KEY", "env-key")
    with Gradius() as c:
        assert c._config.api_key == "env-key"
        assert "env-key" not in repr(c)


def test_missing_api_key_raises(monkeypatch):
    monkeypatch.delenv("GRADIUS_API_KEY", raising=False)
    with pytest.raises(GradiusConfigError):
        Gradius()


def test_base_url_from_env(monkeypatch, recorder):
    monkeypatch.setenv("GRADIUS_BASE_URL", "https://staging.example.test/")
    http = httpx.Client(transport=httpx.MockTransport(recorder))
    c = Gradius(api_key=TEST_KEY, http_client=http)
    c.utility.get_ad(chat_id="c", user_id="u")
    assert str(recorder.last.url).startswith("https://staging.example.test/v1/native/utility_service/chat")


def test_headers(client, recorder):
    client.utility.get_ad(chat_id="c", user_id="u")
    h = recorder.last.headers
    assert h["Auth"] == TEST_KEY
    assert h["Accept"] == "application/json"
    assert h["Content-Type"] == "application/json"
    assert h["User-Agent"] == f"gradius-py/{gradius.__version__}"


def test_default_headers_merged(recorder):
    http = httpx.Client(transport=httpx.MockTransport(recorder))
    c = Gradius(api_key=TEST_KEY, http_client=http, default_headers={"X-Trace": "1"})
    c.utility.get_ad(chat_id="c", user_id="u")
    assert recorder.last.headers["X-Trace"] == "1"


def test_custom_timeout_per_request(recorder):
    seen = {}

    def handler(request):
        seen.update(request.extensions["timeout"])
        return httpx.Response(200, json=NO_AD_RESPONSE)

    recorder.handler = handler
    http = httpx.Client(transport=httpx.MockTransport(recorder))
    c = Gradius(api_key=TEST_KEY, http_client=http, timeout=3)
    c.utility.get_ad(chat_id="c", user_id="u")
    assert seen["read"] == 3
    c.utility.get_ad(chat_id="c", user_id="u", timeout=1.5)
    assert seen["read"] == 1.5


# --------------------------------------------------------------------------- #
# Dialogue
# --------------------------------------------------------------------------- #


def test_dialogue_user_message(client, recorder):
    recorder.respond(200, [])
    res = client.dialogue.user_message(
        chat_id="chat_1", user_id="user_42", text="Как выбрать CRM?", user_metadata={"platform": "web"}
    )
    assert isinstance(res, DialogueResponse)
    assert not res and len(res) == 0 and res.native_text_ad() is None

    req = recorder.last
    assert req.method == "POST"
    assert req.url.path == "/v1/native/dialogue_model/chat"
    assert dict(req.url.params) == {"chat_id": "chat_1", "user_id": "user_42", "role": "user", "lang": "ru"}
    assert recorder.last_json() == {"text": "Как выбрать CRM?", "user_metadata": {"platform": "web"}}


def test_dialogue_assistant_with_ad(client, recorder):
    recorder.respond(200, DIALOGUE_AD)
    res = client.dialogue.assistant_message(
        chat_id="chat_1", user_id="user_42", text="Ответ", model_version="gpt-4.1-mini", lang="en"
    )
    params = dict(recorder.last.url.params)
    assert params["role"] == "assistant"
    assert params["model_version"] == "gpt-4.1-mini"
    assert params["lang"] == "en"

    assert res.has_ads and len(res) == 1
    ad = res.native_text_ad()
    assert ad is res[0]
    assert ad.is_native_text_ad
    assert ad.content.insert_index == 5
    assert ad.show_price == 1.2 and ad.click_price == 45
    assert res.apply_to("Hello world") == "Hello Попробуйте [Gradius CRM](https://api.adlean.pro/r/c).  world"


def test_dialogue_without_model_version_and_lang(client, recorder):
    recorder.respond(200, [])
    client.dialogue.send(chat_id="c", user_id="u", role="user", text="hi", lang=None)
    params = dict(recorder.last.url.params)
    assert "model_version" not in params and "lang" not in params
    assert recorder.last_json()["user_metadata"] == {}


def test_dialogue_web_banner(client, recorder):
    recorder.respond(
        200,
        [
            {"type": "banner", "content": {"format": "web", "content": "\nbanner@gradius.pro/abc\n"}},
            {"type": "banner", "content": {"format": "other", "content": "x"}},
        ],
    )
    res = client.dialogue.assistant_message(chat_id="c", user_id="u", text="&&&banner&&&")
    banners = res.web_banners()
    assert len(banners) == 1
    assert banners[0].content.content == "\nbanner@gradius.pro/abc\n"
    assert res.native_text_ad() is None
    assert res.apply_to("ответ") == "ответ"


@pytest.mark.parametrize(
    "kwargs",
    [
        dict(chat_id="", user_id="u", role="user", text="t"),
        dict(chat_id="c", user_id="  ", role="user", text="t"),
        dict(chat_id="c", user_id="u", role="system", text="t"),
        dict(chat_id="c", user_id="u", role="user", text="t", lang="rus"),
    ],
)
def test_dialogue_validation(client, recorder, kwargs):
    with pytest.raises(ValueError):
        client.dialogue.send(**kwargs)
    assert recorder.requests == []


def test_dialogue_non_list_response(client, recorder):
    recorder.respond(200, {"have_ads": False})
    with pytest.raises(InvalidResponseError) as ei:
        client.dialogue.user_message(chat_id="c", user_id="u", text="t")
    assert ei.value.response is not None


# --------------------------------------------------------------------------- #
# Generation
# --------------------------------------------------------------------------- #


def test_generation(client, recorder):
    recorder.respond(200, AD_RESPONSE)
    res = client.generation.get_ad(
        chat_id="image_session_77",
        user_id="user_42",
        text="Сгенерируй обложку",
        model_version="image-v3",
        user_metadata={"surface": "result_caption"},
    )
    req = recorder.last
    assert req.url.path == "/v1/native/generation_model/chat"
    assert dict(req.url.params) == {
        "chat_id": "image_session_77", "user_id": "user_42", "lang": "ru", "model_version": "image-v3",
    }
    assert "role" not in req.url.params
    assert recorder.last_json() == {"text": "Сгенерируй обложку", "user_metadata": {"surface": "result_caption"}}

    assert isinstance(res, AdResponse) and res and res.have_ads
    assert res.content.startswith("Сохраните файлы")
    assert res.ad_context.campaign_id == 133
    assert res.ad_context.similarity == 0.9
    assert res.ad_context.intent_id == 18
    assert res.price.show_price == 1.15 and res.price.click_price == 39
    assert res.cta_text == "Gradius Cloud" and res.cta_link == "https://api.adlean.pro/r/c"
    assert res.raw == AD_RESPONSE


def test_generation_no_ad(client, recorder):
    recorder.respond(200, NO_AD_RESPONSE)
    res = client.generation.get_ad(chat_id="c", user_id="u", text="t")
    assert not res
    assert res.content is None and res.ad_context is None
    assert res.price.show_price == 0


# --------------------------------------------------------------------------- #
# Utility
# --------------------------------------------------------------------------- #


def test_utility_both_texts(client, recorder):
    recorder.respond(200, AD_RESPONSE)
    res = client.utility.get_ad(
        chat_id="utility_session_7",
        user_id="user_42",
        user_text_request="Найди трек",
        model_text_answer="Нашел",
        user_metadata={"tool": "music_downloader"},
    )
    req = recorder.last
    assert req.url.path == "/v1/native/utility_service/chat"
    # utility не принимает model_version и lang
    assert dict(req.url.params) == {"chat_id": "utility_session_7", "user_id": "user_42"}
    assert recorder.last_json() == {
        "user_metadata": {"tool": "music_downloader"},
        "user_text_request": "Найди трек",
        "model_text_answer": "Нашел",
    }
    assert res.have_ads


def test_utility_no_texts_sends_nulls(client, recorder):
    recorder.respond(200, NO_AD_RESPONSE)
    res = client.utility.get_ad(chat_id="c", user_id="u", user_metadata={"tool": "group_helper_bot"})
    assert recorder.last_json() == {
        "user_metadata": {"tool": "group_helper_bot"},
        "user_text_request": None,
        "model_text_answer": None,
    }
    assert res.have_ads is False


def test_utility_rejects_model_version(client):
    with pytest.raises(TypeError):
        client.utility.get_ad(chat_id="c", user_id="u", model_version="x")  # type: ignore[call-arg]


def test_utility_empty_list_is_no_ad(client, recorder):
    recorder.respond(200, [])
    assert client.utility.get_ad(chat_id="c", user_id="u").have_ads is False


def test_utility_missing_have_ads(client, recorder):
    recorder.respond(200, {"content": "x"})
    with pytest.raises(InvalidResponseError):
        client.utility.get_ad(chat_id="c", user_id="u")


# --------------------------------------------------------------------------- #
# Thinking
# --------------------------------------------------------------------------- #


def test_thinking(client, recorder):
    recorder.respond(200, AD_RESPONSE)
    res = client.thinking.get_ad(chat_id="chat_1", user_id="user_42", text="А какие CRM?", model_version="m")
    req = recorder.last
    assert req.url.path == "/v1/thinking/dialogue_model/chat"
    assert dict(req.url.params) == {
        "chat_id": "chat_1", "user_id": "user_42", "role": "user", "lang": "ru", "model_version": "m",
    }
    assert recorder.last_json() == {"text": "А какие CRM?", "user_metadata": {}}
    assert res.have_ads


def test_thinking_assistant_role(client, recorder):
    recorder.respond(200, NO_AD_RESPONSE)
    res = client.thinking.get_ad(chat_id="c", user_id="u", text="t", role="assistant")
    assert recorder.last.url.params["role"] == "assistant"
    assert not res


# --------------------------------------------------------------------------- #
# Ошибки
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize(
    "status, exc",
    [
        (401, AuthenticationError),
        (400, BadRequestError),
        (422, UnprocessableEntityError),
        (429, RateLimitError),
        (500, ServerError),
        (503, ServerError),
    ],
)
def test_http_errors(client, recorder, status, exc):
    recorder.respond(status, {"detail": "boom"})
    with pytest.raises(exc) as ei:
        client.utility.get_ad(chat_id="c", user_id="u")
    err = ei.value
    assert err.status_code == status
    assert err.body == {"detail": "boom"}
    assert "boom" in str(err)
    assert isinstance(err, gradius.APIStatusError)


def test_422_is_bad_request(client, recorder):
    recorder.respond(422, {"detail": [{"loc": ["query", "user_id"], "msg": "field required"}]})
    with pytest.raises(BadRequestError):
        client.utility.get_ad(chat_id="c", user_id="u")


def test_error_with_text_body(client, recorder):
    recorder.respond(502, text="Bad gateway")
    with pytest.raises(ServerError) as ei:
        client.utility.get_ad(chat_id="c", user_id="u")
    assert ei.value.body == "Bad gateway"


def test_non_json_success(client, recorder):
    recorder.respond(200, text="<html>")
    with pytest.raises(InvalidResponseError):
        client.utility.get_ad(chat_id="c", user_id="u")


def test_timeout_error(client, recorder):
    def handler(request):
        raise httpx.ReadTimeout("slow", request=request)

    recorder.handler = handler
    with pytest.raises(APITimeoutError):
        client.utility.get_ad(chat_id="c", user_id="u")


def test_connection_error_retries(recorder, monkeypatch):
    monkeypatch.setattr("gradius.client.time.sleep", lambda s: None)
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] < 3:
            raise httpx.ConnectError("down", request=request)
        return httpx.Response(200, json=AD_RESPONSE)

    recorder.handler = handler
    http = httpx.Client(transport=httpx.MockTransport(recorder))
    c = Gradius(api_key=TEST_KEY, http_client=http, max_retries=2)
    assert c.utility.get_ad(chat_id="c", user_id="u").have_ads
    assert calls["n"] == 3


def test_connection_error_no_retry_by_default(client, recorder):
    def handler(request):
        raise httpx.ConnectError("down", request=request)

    recorder.handler = handler
    with pytest.raises(APIConnectionError):
        client.utility.get_ad(chat_id="c", user_id="u")
    assert len(recorder.requests) == 1


def test_http_errors_are_not_retried(recorder, monkeypatch):
    monkeypatch.setattr("gradius.client.time.sleep", lambda s: None)
    recorder.respond(500, {})
    http = httpx.Client(transport=httpx.MockTransport(recorder))
    c = Gradius(api_key=TEST_KEY, http_client=http, max_retries=3)
    with pytest.raises(ServerError):
        c.utility.get_ad(chat_id="c", user_id="u")
    assert len(recorder.requests) == 1


def test_raw_request(client, recorder):
    recorder.respond(200, {"anything": 1})
    data = client.request("/v1/custom", params={"chat_id": "c"}, json={"a": 1})
    assert data == {"anything": 1}
    assert recorder.last.url.path == "/v1/custom"
