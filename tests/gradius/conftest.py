import json
from typing import Any, Callable, List, Optional

import httpx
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


class Recorder:
    """Мок-транспорт httpx: отдаёт заранее заданные ответы и запоминает запросы."""

    def __init__(self) -> None:
        self.requests: List[httpx.Request] = []
        self.handler: Callable[[httpx.Request], httpx.Response] = lambda r: httpx.Response(200, json=NO_AD_RESPONSE)

    def respond(self, status: int = 200, json_body: Any = None, *, text: Optional[str] = None) -> None:
        def handler(request: httpx.Request) -> httpx.Response:
            if text is not None:
                return httpx.Response(status, text=text)
            return httpx.Response(status, json=json_body)

        self.handler = handler

    def __call__(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        return self.handler(request)

    @property
    def last(self) -> httpx.Request:
        return self.requests[-1]

    def last_json(self) -> Any:
        return json.loads(self.last.content)


@pytest.fixture
def recorder() -> Recorder:
    return Recorder()


@pytest.fixture
def client(recorder):
    from gradius import Gradius

    http = httpx.Client(transport=httpx.MockTransport(recorder))
    c = Gradius(api_key=TEST_KEY, http_client=http)
    yield c
    http.close()


@pytest.fixture
def make_async_client(recorder):
    from gradius import AsyncGradius

    def factory(**kwargs: Any) -> AsyncGradius:
        http = httpx.AsyncClient(transport=httpx.MockTransport(recorder))
        return AsyncGradius(api_key=TEST_KEY, http_client=http, **kwargs)

    return factory
