"""Типизированные модели запросов и ответов Gradius API v1.

Все модели — неизменяемые dataclass'ы. У каждой модели ответа есть поле ``raw``
с исходным JSON, чтобы не терять поля, которые API может добавить позже.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Iterator, List, Literal, Mapping, Optional, Sequence

from .errors import InvalidResponseError

__all__ = [
    "Role",
    "NATIVE_TEXT_AD",
    "BANNER",
    "PlacementContent",
    "Placement",
    "DialogueResponse",
    "AdContext",
    "Price",
    "AdResponse",
]

Role = Literal["user", "assistant"]

#: Тип нативной текстовой вставки в ответ диалоговой модели.
NATIVE_TEXT_AD = "native-text-ad"
#: Тип баннерной вставки для сайтов (рендерится скриптом bns.js).
BANNER = "banner"


def _num(value: Any, default: float = 0.0) -> float:
    if value is None:
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _opt_int(value: Any) -> Optional[int]:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Dialogue endpoint: массив вставок
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class PlacementContent:
    """Содержимое вставки (поле ``content`` элемента массива).

    * для ``native-text-ad``: ``insert_index`` + markdown ``content``;
    * для ``banner``: ``format`` (например ``"web"``) + строка-маркер ``content``
      вида ``banner@gradius.pro/<key>``.
    """

    content: Optional[str] = None
    insert_index: Optional[int] = None
    format: Optional[str] = None
    raw: Any = None

    @classmethod
    def from_json(cls, data: Any) -> "PlacementContent":
        if isinstance(data, str):
            # На всякий случай: в TS-типах документации content может быть строкой.
            return cls(content=data, raw=data)
        if not isinstance(data, Mapping):
            return cls(raw=data)
        return cls(
            content=data.get("content"),
            insert_index=_opt_int(data.get("insert_index")),
            format=data.get("format"),
            raw=dict(data),
        )


@dataclass(frozen=True)
class Placement:
    """Одна рекламная вставка из ответа dialogue endpoint."""

    type: str
    content: PlacementContent
    show_price: float = 0.0
    click_price: float = 0.0
    cta_text: Optional[str] = None
    cta_link: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_native_text_ad(self) -> bool:
        return self.type == NATIVE_TEXT_AD

    @property
    def is_web_banner(self) -> bool:
        return self.type == BANNER and self.content.format == "web"

    @classmethod
    def from_json(cls, data: Any) -> "Placement":
        if not isinstance(data, Mapping):
            raise InvalidResponseError(f"Ожидался объект вставки, получено: {type(data).__name__}")
        return cls(
            type=str(data.get("type", "")),
            content=PlacementContent.from_json(data.get("content")),
            show_price=_num(data.get("show_price")),
            click_price=_num(data.get("click_price")),
            cta_text=data.get("cta_text"),
            cta_link=data.get("cta_link"),
            raw=dict(data),
        )


@dataclass(frozen=True)
class DialogueResponse(Sequence[Placement]):
    """Ответ ``/v1/native/dialogue_model/chat``: список вставок.

    Пустой список — штатный no-ad. Объект ведёт себя как последовательность
    (``len``, итерация, индексация) и приводится к ``False``, если рекламы нет.
    """

    placements: List[Placement] = field(default_factory=list)
    raw: Any = None

    @classmethod
    def from_json(cls, data: Any) -> "DialogueResponse":
        if not isinstance(data, list):
            raise InvalidResponseError(
                f"Dialogue endpoint должен вернуть JSON-массив, получено: {type(data).__name__}"
            )
        return cls(placements=[Placement.from_json(item) for item in data], raw=data)

    # --- Sequence protocol -------------------------------------------------
    def __getitem__(self, index):  # type: ignore[override]
        return self.placements[index]

    def __len__(self) -> int:
        return len(self.placements)

    def __iter__(self) -> Iterator[Placement]:
        return iter(self.placements)

    def __bool__(self) -> bool:
        return bool(self.placements)

    # --- helpers -----------------------------------------------------------
    @property
    def has_ads(self) -> bool:
        return bool(self.placements)

    def native_text_ad(self) -> Optional[Placement]:
        """Первая вставка ``native-text-ad`` или ``None``."""
        return next((p for p in self.placements if p.is_native_text_ad), None)

    def web_banners(self) -> List[Placement]:
        """Все вставки ``type="banner"`` с ``content.format="web"``."""
        return [p for p in self.placements if p.is_web_banner]

    def apply_to(self, answer: str) -> str:
        """Вставить ``native-text-ad`` в ответ модели по ``insert_index``.

        Если вставки нет — ответ возвращается без изменений.
        """
        from .helpers import insert_native_ad  # локальный импорт против цикла

        placement = self.native_text_ad()
        return insert_native_ad(answer, placement) if placement else answer


# --------------------------------------------------------------------------- #
# Generation / utility / thinking endpoints: объект с баннером
# --------------------------------------------------------------------------- #


@dataclass(frozen=True)
class AdContext:
    """Контекст показа рекламы."""

    campaign_id: Optional[int] = None
    url: Optional[str] = None
    product_url: Optional[str] = None
    similarity: Optional[float] = None
    intent_id: Optional[int] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    @classmethod
    def from_json(cls, data: Any) -> Optional["AdContext"]:
        if data is None:
            return None
        if not isinstance(data, Mapping):
            raise InvalidResponseError("Поле ad_context должно быть объектом или null")
        similarity = data.get("similarity")
        return cls(
            campaign_id=_opt_int(data.get("campaign_id")),
            url=data.get("url"),
            product_url=data.get("product_url"),
            similarity=None if similarity is None else _num(similarity),
            intent_id=_opt_int(data.get("intent_id")),
            raw=dict(data),
        )


@dataclass(frozen=True)
class Price:
    """Цена показа и клика (в рублях)."""

    show_price: float = 0.0
    click_price: float = 0.0

    @classmethod
    def from_json(cls, data: Any) -> "Price":
        if not isinstance(data, Mapping):
            return cls()
        return cls(show_price=_num(data.get("show_price")), click_price=_num(data.get("click_price")))


@dataclass(frozen=True)
class AdResponse:
    """Ответ generation / utility / thinking endpoint'ов.

    ``have_ads=False`` — штатный no-ad: рекламу показывать не нужно.
    Объект приводится к ``bool`` по ``have_ads``.
    """

    have_ads: bool
    content: Optional[str] = None
    ad_context: Optional[AdContext] = None
    price: Price = field(default_factory=Price)
    cta_text: Optional[str] = None
    cta_link: Optional[str] = None
    raw: Dict[str, Any] = field(default_factory=dict)

    def __bool__(self) -> bool:
        return self.have_ads

    @classmethod
    def from_json(cls, data: Any) -> "AdResponse":
        # Документация (раздел «Error handling guidance» в llms.txt) местами
        # называет no-ad пустым массивом для всех endpoint'ов — поддерживаем и это.
        if isinstance(data, list) and not data:
            return cls(have_ads=False, raw={})
        if not isinstance(data, Mapping):
            raise InvalidResponseError(
                f"Ожидался JSON-объект с полем have_ads, получено: {type(data).__name__}"
            )
        if "have_ads" not in data:
            raise InvalidResponseError("В ответе нет обязательного поля have_ads")
        return cls(
            have_ads=bool(data.get("have_ads")),
            content=data.get("content"),
            ad_context=AdContext.from_json(data.get("ad_context")),
            price=Price.from_json(data.get("price")),
            cta_text=data.get("cta_text"),
            cta_link=data.get("cta_link"),
            raw=dict(data),
        )
