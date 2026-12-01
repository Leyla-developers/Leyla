"""Единый стиль всех сообщений бота — Discord Components V2.

Любое сообщение Лейлы собирается через этот модуль: примитивами вручную
или целиком через :func:`message`. Стиль переключается центрально:

- ``USE_CONTAINER = True``  — карточка-Container с акцентным цветом;
- ``USE_CONTAINER = False`` — голые TextDisplay, разделённые Separator-ами.

Синтаксический сахар::

    message("Просто текст")                # карточка с текстом
    message(title="Заголовок", description="Описание",
            fields=[("Имя", "Значение")], image=..., footer="подвал")
    message(text_display("а"), separator(), "б")   # str -> TextDisplay
    container("Заголовок", separator(), "Тело")    # те же правила обёртки
    send(inter, [text_display("..."), separator(), text_display("...")])
"""

from collections.abc import Callable, Iterable, Mapping, Sequence
from typing import Any, cast

import discord
from discord import ui

_Item = ui.Item[Any]
_Component = str | _Item
_AnyView = ui.View | ui.LayoutView

#: Поле сообщения: mapping с ключами name/value либо пара (name, value).
Field = Mapping[str, object] | tuple[object, object]
__all__ = [
    "ACCENT_COLOR",
    "USE_CONTAINER",
    "container",
    "footer_display",
    "media",
    "message",
    "section",
    "separator",
    "text_display",
]

#: Акцентный цвет всех сообщений бота (Container accent).
ACCENT_COLOR = 0xA8A6F0

USE_CONTAINER = True

#: Реклама под сообщениями: центральный выключатель (в будущем — по подписке).
ADVERTISE = True

#: Поставщик баннеров; подключается ботом (см. services.ads) через set_ad_source.
_ad_source: Callable[[], Any] | None = None


def set_ad_source(source: Callable[[], Any]) -> None:
    """Подключить поставщика рекламных баннеров (обычно ``lambda: bot.ads.banner``)."""
    global _ad_source
    _ad_source = source


def _ad_banner() -> Any:
    if _ad_source is None:
        return None
    return _ad_source()

def _spacing(spacing: str | discord.SeparatorSpacing) -> discord.SeparatorSpacing:
    if isinstance(spacing, str):
        return discord.SeparatorSpacing[{"big": "large"}.get(spacing.lower(), spacing.lower())]
    return spacing


def text_display(content: str, **kwargs: Any) -> ui.TextDisplay[Any]:
    """Блок текста (поддерживает markdown-разметку Discord)."""
    display: ui.TextDisplay[Any] = ui.TextDisplay(content, **kwargs)
    return display


def separator(
    *,
    visible: bool = True,
    spacing: str | discord.SeparatorSpacing = "small",
    **kwargs: Any,
) -> ui.Separator[Any]:
    """Разделитель между блоками; ``spacing``: 'small' | 'big'."""
    rule: ui.Separator[Any] = ui.Separator(visible=visible, spacing=_spacing(spacing), **kwargs)
    return rule


def container(
    *children: _Component,
    color: int | discord.Colour | None = None,
    spoiler: bool = False,
    **kwargs: Any,
) -> ui.Container[Any]:
    """Карточка с акцентной полосой слева. Строки оборачиваются в TextDisplay."""
    card: ui.Container[Any] = ui.Container(
        *(_wrap(child) for child in children),
        accent_color=ACCENT_COLOR if color is None else color,
        spoiler=spoiler,
        **kwargs,
    )
    return card


def section(*children: _Component, accessory: str | ui.Item[Any], **kwargs: Any) -> ui.Section[Any]:
    """Текст с аксессуаром справа (thumbnail-картинка или кнопка)."""
    if isinstance(accessory, str):
        accessory = ui.Thumbnail(accessory)
    block: ui.Section[Any] = ui.Section(
        *(_wrap(child) for child in children), accessory=accessory, **kwargs
    )
    return block


def media(
    *items: str | discord.MediaGalleryItem,
    description: str | None = None,
    spoiler: bool = False,
) -> ui.MediaGallery[Any]:
    """Галерея изображений (1-10 ссылок)."""
    gallery_items: list[discord.MediaGalleryItem] = [
        item
        if isinstance(item, discord.MediaGalleryItem)
        else discord.MediaGalleryItem(item, description=description, spoiler=spoiler)
        for item in items
    ]
    gallery: ui.MediaGallery[Any] = ui.MediaGallery(*gallery_items)
    return gallery


def footer_display(text: str) -> ui.TextDisplay[Any]:
    """Подвал сообщения мелким шрифтом."""
    return text_display(f"-# {text}")

def interactive_rows(view: _AnyView) -> list[ui.ActionRow[Any]]:
    """Кнопки/селекты классического view, свёрнутые в ActionRow-ы.

    На верхнем уровне CV2-сообщения интерактивные элементы запрещены —
    кнопки группируются в один ряд, каждый селект получает свой.
    """
    buttons = [item for item in view.children if isinstance(item, ui.Button)]
    others = [cast("_Item", item) for item in view.children if not isinstance(item, ui.Button)]

    rows = [ui.ActionRow(*cast("list[_Item]", buttons))] if buttons else []
    rows.extend(ui.ActionRow(item) for item in others)
    return rows


def _wrap(block: _Component) -> _Item:
    return text_display(block) if isinstance(block, str) else block
def _field_text(field: Field) -> str:
    """Поле сообщения: mapping с ключами name/value или кортеж (name, value)."""
    if isinstance(field, Mapping):
        name = field.get("name")
        value = field.get("value")
    else:
        name, value = field

    return f"**{name}**\n{value}"


def _footer_text(footer: Any) -> str | None:
    if footer is None:
        return None
    if isinstance(footer, str):
        return footer
    if isinstance(footer, dict):
        mapping = cast("dict[str, Any]", footer)
        text = mapping.get("text")
        return text if isinstance(text, str) else None
    text = getattr(footer, "text", None)
    return text if isinstance(text, str) else None


def message(
    *blocks: _Component | Sequence[_Component],
    title: str | None = None,
    description: str | None = None,
    url: str | None = None,
    fields: Iterable[Field] | None = None,
    image: str | None = None,
    thumbnail: str | None = None,
    footer: Any = None,
    color: int | discord.Colour | bool | None = None,
    view: _AnyView | None = None,
    advertise: bool = True,
    **kwargs: Any,
) -> ui.LayoutView:
    """Собирает сообщение в едином стиле бота и возвращает LayoutView.

    Семантика повторяет эмбеды (title/description/fields/image/thumbnail/footer)
    плюс позиционные блоки-примитивы. ``color=False`` отключает Container
    независимо от ``USE_CONTAINER``. Интерактивные компоненты из ``view``
    (кнопки, селекты) переносятся в сообщение.

    Под любым сообщением добавляется рекламный блок (если есть закэшированный
    баннер): маленький сепаратор и текст рекламы; без контейнера — ещё и
    кнопка-переход. ``advertise=False`` отключает рекламу для конкретного
    вызова (будущая подписка), ``ADVERTISE=False`` — для всего бота.
    """
    parts: list[_Item] = []

    header = f"## [{title}]({url})" if title and url else f"## {title}" if title else None
    body = [text for text in (header, description) if text]

    if thumbnail and body:
        parts.append(section(*body, accessory=thumbnail))
    else:
        parts.extend(text_display(text) for text in body)
        if thumbnail:
            parts.append(media(thumbnail))

    if fields:
        parts.append(separator())
        parts.extend(text_display(_field_text(field)) for field in fields)

    # message([...]) — список компонентов целиком
    flat: list[_Component] = []
    if blocks and isinstance(blocks[0], (list, tuple)):
        flat.extend(blocks[0])
    else:
        flat.extend(cast("Sequence[_Component]", blocks))
    parts.extend(_wrap(block) for block in flat)

    if image:
        parts.append(media(image))

    footer_text = _footer_text(footer)
    if footer_text:
        parts.append(separator(spacing="big"))
        parts.append(footer_display(footer_text))

    banner = _ad_banner() if advertise and ADVERTISE else None
    if banner is not None:
        if parts:
            parts.append(separator())
        parts.append(text_display(banner.content))

    if not parts and view is None:
        raise ValueError("пустое сообщение: не передано ни одного блока")

    layout: ui.LayoutView = ui.LayoutView(**kwargs)
    use_container = USE_CONTAINER and color is not False and bool(parts)
    if use_container:
        layout.add_item(container(*parts, color=color if color is not None else ACCENT_COLOR))
    else:
        for part in parts:
            layout.add_item(part)
        # кнопка рекламодателя — только в бескарточном стиле
        if banner is not None and banner.cta_link and banner.cta_text:
            button: discord.ui.Button[discord.ui.View] = discord.ui.Button(
                style=discord.ButtonStyle.link, url=banner.cta_link, label=banner.cta_text
            )
            layout.add_item(discord.ui.ActionRow[Any](button))

    if view is not None:
        for row in interactive_rows(view):
            layout.add_item(row)

    return layout
