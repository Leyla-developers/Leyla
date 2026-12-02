import json
from collections.abc import Callable, Mapping
from typing import Any
from urllib.parse import urlparse

import pytest

TEST_KEY = "test-key-not-real"

AD_RESPONSE = {
    "have_ads": True,
    "content": "Сохраните файлы в [Gradius Cloud](https://api.adlean.pro/r/c).",
    "ad_context": {
        "campaign_id": 133,
        "url": "https://api.adlean.pro/r/c",
        "product_url": "https://gradius.pro",
        "similarity": 0.9,
        "intent_id": 18,
    },
    "price": {"show_price": 1.15, "click_price": 39},
    "cta_text": "Gradius Cloud",
    "cta_link": "https://api.adlean.pro/r/c",
}

NO_AD_RESPONSE = {
    "have_ads": False,
    "content": None,
    "ad_context": None,
    "price": {"show_price": 0, "click_price": 0},
    "cta_text": None,
    "cta_link": None,
}

DIALOGUE_AD = [
    {
        "type": "native-text-ad",
        "content": {"insert_index": 5, "content": "Попробуйте [Gradius CRM](https://api.adlean.pro/r/c)."},
        "show_price": 1.2,
        "click_price": 45,
    }
]


class FakeURL:
    def __init__(self, url: str, params: Mapping[str, str]) -> None:
        self.params = dict(params)
        self.path = urlparse(url).path


class FakeRequest:
    def __init__(self, url: str, headers: Mapping[str, str], params: Mapping[str, str], body: str | None) -> None:
        self.url = FakeURL(url, params)
        self.headers = dict(headers)
        self.content = body


class FakeResponse:
    def __init__(self, status: int, json_body: Any = None, text: str | None = None) -> None:
        self.status = status
        self._json = json_body
        self._text = text if text is not None else (json.dumps(json_body) if json_body is not None else "")
        self.headers: dict[str, str] = {}

    async def json(self) -> Any:
        if self._json is None:
            raise ValueError("no json body")
        return self._json

    async def text(self) -> str:
        return self._text


class _PostContext:
    def __init__(self, response: FakeResponse) -> None:
        self._response = response

    async def __aenter__(self) -> FakeResponse:
        return self._response

    async def __aexit__(self, *exc: Any) -> None:
        return None


class FakeSession:
    """Мок ``aiohttp.ClientSession``: отдаёт заранее заданные ответы и запоминает запросы."""

    def __init__(self, recorder: "Recorder") -> None:
        self._recorder = recorder
        self.closed = False

    def post(self, url: str, *, headers: Mapping[str, str] | None = None, **kwargs: Any) -> _PostContext:
        params = kwargs.get("params") or {}
        body = json.dumps(kwargs["json"]) if kwargs.get("json") is not None else None
        request = FakeRequest(url, headers or {}, params, body)
        self._recorder.requests.append(request)
        return _PostContext(self._recorder.handler(request))

    async def close(self) -> None:
        self.closed = True


class Recorder:
    def __init__(self) -> None:
        self.requests: list[FakeRequest] = []
        self.sessions: list[FakeSession] = []
        self.handler: Callable[[FakeRequest], FakeResponse] = lambda r: FakeResponse(200, json_body=NO_AD_RESPONSE)

    def respond(self, status: int = 200, json_body: Any = None, *, text: str | None = None) -> None:
        def handler(request: FakeRequest) -> FakeResponse:
            return FakeResponse(status, json_body=json_body, text=text)

        self.handler = handler

    def make_session(self) -> FakeSession:
        session = FakeSession(self)
        self.sessions.append(session)
        return session

    @property
    def last(self) -> FakeRequest:
        return self.requests[-1]

    def last_json(self) -> Any:
        return json.loads(self.last.content or "null")


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def make_client(recorder: Recorder):
    from gradius import Gradius

    def factory(**kwargs: Any) -> Gradius:
        return Gradius(
            api_key=TEST_KEY,
            session=recorder.make_session(),  # type: ignore[arg-type]
            **kwargs,
        )

    return factory
