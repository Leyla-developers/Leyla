from collections.abc import Sequence
from typing import Any, cast

import discord

from leyla.tools import ui

__all__ = ["send"]


async def send(
    interaction: discord.Interaction[Any],
    content: Any = None,
    view: discord.ui.View | discord.ui.LayoutView | None = None,
    **kwargs: Any,
) -> discord.WebhookMessage | None:
    """Аналог `inter.send` из disnake в едином стиле бота (Components V2).

    Отвечает на взаимодействие, если ответа ещё не было, иначе отправляет
    follow-up. Любой текст/компоненты оборачиваются в стиль из ``Tools.ui``::

        send(inter, "Текст")                        # карточка с текстом
        send(inter, [text_display("..."), separator()])
        send(inter, view=message(title="Готовое сообщение"))
        send(inter, "Текст", view=SupportButton())  # стиль + кнопки
    """
    layout: discord.ui.LayoutView | None = None

    if content is not None:
        if isinstance(content, (str, discord.ui.Item)):
            layout = ui.message(cast("str | discord.ui.Item[Any]", content))
        elif isinstance(content, (list, tuple)):
            layout = ui.message(*cast("Sequence[Any]", content))
        else:
            raise TypeError(f"неподдерживаемый content: {type(content).__name__}")

    if view is not None:
        if layout is None and isinstance(view, discord.ui.LayoutView):
            layout = view
        elif layout is None:
            layout = ui.message(view=view)
        else:
            for row in ui.interactive_rows(view):
                layout.add_item(row)

    if layout is not None:
        kwargs["view"] = layout

    if interaction.response.is_done():
        return cast("discord.WebhookMessage", await interaction.followup.send(**kwargs))

    await interaction.response.send_message(**kwargs)
    return None
