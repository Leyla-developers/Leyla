import pytest

from gradius import (
    AdResponse,
    DialogueResponse,
    InvalidResponseError,
    Placement,
    insert_native_ad,
    sanitize_headers,
)

from .conftest import AD_RESPONSE, DIALOGUE_AD


def test_insert_native_ad_matches_docs_reference():
    answer = "Для старта подойдет CRM с простой аналитикой."
    raw = {"insert_index": 19, "content": "AD"}
    expected = f"{answer[:19]} AD {answer[19:]}"
    assert insert_native_ad(answer, raw) == expected
    assert insert_native_ad(answer, {"type": "native-text-ad", "content": raw}) == expected
    assert insert_native_ad(answer, Placement.from_json({"type": "native-text-ad", "content": raw})) == expected


def test_insert_native_ad_clamps_index():
    assert insert_native_ad("abc", {"insert_index": 100, "content": "X"}) == "abc X "
    assert insert_native_ad("abc", {"insert_index": -5, "content": "X"}) == " X abc"


def test_insert_native_ad_requires_fields():
    with pytest.raises(ValueError):
        insert_native_ad("abc", {"content": {"format": "web", "content": "banner@gradius.pro/x"}})


def test_sanitize_headers():
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept-Language": "ru-RU",
        "Cookie": "sid=1",
        "Authorization": "Bearer x",
        "Proxy-Authorization": "x",
        "Auth": "key",
        "X-Api-Key": "k",
        "X-Session-Token": "t",
        "X-Custom-Secret": "s",
        "Sec-CH-UA-Mobile": "?0",
    }
    assert sanitize_headers(headers) == {
        "user-agent": "Mozilla/5.0",
        "accept-language": "ru-RU",
        "sec-ch-ua-mobile": "?0",
    }
    assert sanitize_headers([("X-Forwarded-For", "1.2.3.4")], extra_blocked=["x-forwarded-for"]) == {}


def test_dialogue_response_sequence():
    res = DialogueResponse.from_json(DIALOGUE_AD)
    assert list(res) == res.placements
    assert res.raw == DIALOGUE_AD
    assert res[0].raw == DIALOGUE_AD[0]


def test_dialogue_response_bad_item():
    with pytest.raises(InvalidResponseError):
        DialogueResponse.from_json(["oops"])


def test_ad_response_parsing_tolerates_partial_context():
    data = dict(AD_RESPONSE, ad_context={"campaign_id": 127})
    res = AdResponse.from_json(data)
    assert res.ad_context.campaign_id == 127
    assert res.ad_context.url is None and res.ad_context.similarity is None


def test_ad_response_bad_context():
    with pytest.raises(InvalidResponseError):
        AdResponse.from_json(dict(AD_RESPONSE, ad_context="x"))


def test_placement_string_content():
    p = Placement.from_json({"type": "x", "content": "markdown"})
    assert p.content.content == "markdown" and p.content.insert_index is None
