"""Типизированные модели запросов и ответов Gradius API v1."""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, SupportsIndex, cast

from .errors import InvalidResponseError

__all__ = [
    "BANNER",
    "NATIVE_TEXT_AD",
    "AdContext",
    "AdResponse",
    "DialogueResponse",
    "Placement",
    "PlacementContent",
    "Price",
]

Role = Literal["user", "assistant"]

NATIVE_TEXT_AD = "native-text-ad"
BANNER = "banner"


def _num(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    if isinstance(value, bool):
        return default
    if isinstance(value, (int, float)):
        return float(value)
    return default


def _opt_int(value: Any) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    return None


def _mapping(data: Any, expected: str) -> Mapping[str, Any]:
    if not isinstance(data, Mapping):
        raise InvalidResponseError(f"{expected}, получено: {type(data).__name__}")
    return cast("Mapping[str, Any]", data)


@dataclass(frozen=True)
class PlacementContent:
    """Содержимое вставки (поле ``content`` элемента массива).

    * для ``native-text-ad``: ``insert_index`` + markdown ``content``;
    * для ``banner``: ``format`` (например ``"web"``) + строка-маркер ``content``
      вида ``banner@gradius.pro/<key>``.
    """

    content: str | None = None
    insert_index: int | None = None
    format: str | None = None
    raw: Any = None

    @classmethod
    def from_json(cls, data: Any) -> PlacementContent:
        if isinstance(data, str):
            return cls(content=data, raw=data)
        if not isinstance(data, Mapping):
            return cls(raw=data)
        mapping = cast("Mapping[str, Any]", data)
        return cls(
            content=cast("str | None", mapping.get("content")),
            insert_index=_opt_int(mapping.get("insert_index")),
            format=cast("str | None", mapping.get("format")),
            raw=dict(mapping),
        )


@dataclass(frozen=True)
class Placement:
    """Одна рекламная вставка из ответа dialogue endpoint."""

    type: str
    content: PlacementContent
    show_price: float = 0.0
    click_price: float = 0.0
    cta_text: str | None = None
    cta_link: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def is_native_text_ad(self) -> bool:
        return self.type == NATIVE_TEXT_AD

    @property
    def is_web_banner(self) -> bool:
        return self.type == BANNER and self.content.format == "web"

    @classmethod
    def from_json(cls, data: Any) -> Placement:
        mapping = _mapping(data, "Ожидался объект вставки")
        return cls(
            type=str(mapping.get("type", "")),
            content=PlacementContent.from_json(mapping.get("content")),
            show_price=_num(mapping.get("show_price")),
            click_price=_num(mapping.get("click_price")),
            cta_text=cast("str | None", mapping.get("cta_text")),
            cta_link=cast("str | None", mapping.get("cta_link")),
            raw=dict(mapping),
        )


@dataclass(frozen=True)
class DialogueResponse:
    """Ответ ``/v1/native/dialogue_model/chat``: список вставок.

    Пустой список — штатный no-ad. Объект ведёт себя как последовательность
    (``len``, итерация, индексация) и приводится к ``False``, если рекламы нет.
    """

    placements: list[Placement] = field(default_factory=list)
    raw: Any = None

    @classmethod
    def from_json(cls, data: Any) -> DialogueResponse:
        if not isinstance(data, list):
            raise InvalidResponseError(
                f"Dialogue endpoint должен вернуть JSON-массив, получено: {type(data).__name__}"
            )
        items = cast("list[Any]", data)
        return DialogueResponse(
            placements=[Placement.from_json(item) for item in items], raw=data
        )

    def __getitem__(self, index: SupportsIndex) -> Placement:
        return self.placements[index]

    def __len__(self) -> int:
        return len(self.placements)

    def __iter__(self) -> Iterator[Placement]:
        return iter(self.placements)

    def __bool__(self) -> bool:
        return bool(self.placements)

    @property
    def has_ads(self) -> bool:
        return bool(self.placements)

    def native_text_ad(self) -> Placement | None:
        """Первая вставка ``native-text-ad`` или ``None``."""
        return next((p for p in self.placements if p.is_native_text_ad), None)

    def web_banners(self) -> list[Placement]:
        """Все вставки ``type="banner"`` с ``content.format="web"``."""
        return [p for p in self.placements if p.is_web_banner]

    def apply_to(self, answer: str) -> str:
        """Вставить ``native-text-ad`` в ответ модели по ``insert_index``.

        Если вставки нет — ответ возвращается без изменений.
        """
        from .helpers import insert_native_ad

        placement = self.native_text_ad()
        return insert_native_ad(answer, placement) if placement else answer


@dataclass(frozen=True)
class AdContext:
    """Контекст показа рекламы."""

    campaign_id: int | None = None
    url: str | None = None
    product_url: str | None = None
    similarity: float | None = None
    intent_id: int | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json(cls, data: Any) -> AdContext | None:
        if data is None:
            return None
        mapping = _mapping(data, "Поле ad_context должно быть объектом или null")
        similarity = mapping.get("similarity")
        return cls(
            campaign_id=_opt_int(mapping.get("campaign_id")),
            url=cast("str | None", mapping.get("url")),
            product_url=cast("str | None", mapping.get("product_url")),
            similarity=None if similarity is None else _num(similarity),
            intent_id=_opt_int(mapping.get("intent_id")),
            raw=dict(mapping),
        )


@dataclass(frozen=True)
class Price:
    """Цена показа и клика (в рублях)."""

    show_price: float = 0.0
    click_price: float = 0.0

    @classmethod
    def from_json(cls, data: Any) -> Price:
        if not isinstance(data, Mapping):
            return cls()
        mapping = cast("Mapping[str, Any]", data)
        return cls(show_price=_num(mapping.get("show_price")), click_price=_num(mapping.get("click_price")))


@dataclass(frozen=True)
class AdResponse:
    """Ответ generation / utility / thinking endpoint'ов.

    ``have_ads=False`` — штатный no-ad: рекламу показывать не нужно.
    Объект приводится к ``bool`` по ``have_ads``.
    """

    have_ads: bool
    content: str | None = None
    ad_context: AdContext | None = None
    price: Price = field(default_factory=Price)
    cta_text: str | None = None
    cta_link: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return self.have_ads

    @classmethod
    def from_json(cls, data: Any) -> AdResponse:
        if isinstance(data, list) and not data:
            return cls(have_ads=False, raw={})
        mapping = _mapping(data, "Ожидался JSON-объект с полем have_ads")
        if "have_ads" not in mapping:
            raise InvalidResponseError("В ответе нет обязательного поля have_ads")
        return cls(
            have_ads=bool(mapping.get("have_ads")),
            content=cast("str | None", mapping.get("content")),
            ad_context=AdContext.from_json(mapping.get("ad_context")),
            price=Price.from_json(mapping.get("price")),
            cta_text=cast("str | None", mapping.get("cta_text")),
            cta_link=cast("str | None", mapping.get("cta_link")),
            raw=dict(mapping),
        )
