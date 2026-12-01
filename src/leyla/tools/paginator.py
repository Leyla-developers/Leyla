from typing import Any

import discord

from leyla.tools.interactions import send
from leyla.tools.ui import message

__all__ = ["Paginator"]


class Paginator:
    """Пагинатор на Components V2.

    Страницы — что угодно, что умеет собирать :func:`Tools.ui.message`
    (строка, компоненты, готовый LayoutView — например, из ``embeds.simple``).
    ``build()`` возвращает LayoutView для отправки; автор-чек и состояние
    кнопок живут в самом пагинаторе, поэтому собирать можно сколько угодно раз.
    """

    NAV_EMOJIS = (
        ("<:double_left_arrow:984444620010311692>", "_first_page"),
        ("<:left_arrow1:984444666797768755>", "_previous_page"),
        ("❌", "_close_paginator"),
        ("<:right_arrow:984444669679255583>", "_next_page"),
        ("<:double_right_arrow:984444618840096798>", "_last_page"),
    )

    def __init__(self, pages: list[Any], author: discord.abc.User) -> None:
        self.author = author
        self.page_index = 0
        self.pages: list[list[discord.ui.Item[Any]]] = [
            list(page.children) if isinstance(page, discord.ui.LayoutView) else list(message(page).children)
            for page in pages
        ] or [list(message("⠀").children)]

        self.buttons: dict[str, discord.ui.Button[Any]] = {}
        for emoji, handler in self.NAV_EMOJIS:
            button = discord.ui.Button[Any](emoji=emoji)
            button.callback = getattr(self, handler)
            self.buttons[handler] = button

    def build(self) -> discord.ui.LayoutView:
        """Собрать сообщение текущей страницы: контент + панель навигации."""
        at_start = self.page_index == 0
        at_end = self.page_index >= len(self.pages) - 1
        self.buttons["_first_page"].disabled = at_start
        self.buttons["_previous_page"].disabled = at_start
        self.buttons["_next_page"].disabled = at_end
        self.buttons["_last_page"].disabled = at_end

        layout = discord.ui.LayoutView()
        for item in self.pages[self.page_index]:
            layout.add_item(item.copy())
        layout.add_item(discord.ui.ActionRow(*self.buttons.values()))
        layout.interaction_check = self.interaction_check  # type: ignore[method-assign]
        return layout

    async def interaction_check(self, inter: discord.Interaction[Any]) -> bool:
        if inter.user.id != self.author.id:
            await send(inter, "Не вы вызывали команду!", ephemeral=True)
            return False

        return True

    async def _update(self, inter: discord.Interaction[Any]) -> None:
        await inter.response.edit_message(view=self.build())

    async def _first_page(self, inter: discord.Interaction[Any]) -> None:
        self.page_index = 0
        await self._update(inter)

    async def _previous_page(self, inter: discord.Interaction[Any]) -> None:
        self.page_index = max(0, self.page_index - 1)
        await self._update(inter)

    async def _close_paginator(self, inter: discord.Interaction[Any]) -> None:
        await inter.response.defer()
        await inter.delete_original_response()

    async def _next_page(self, inter: discord.Interaction[Any]) -> None:
        self.page_index = min(len(self.pages) - 1, self.page_index + 1)
        await self._update(inter)

    async def _last_page(self, inter: discord.Interaction[Any]) -> None:
        self.page_index = len(self.pages) - 1
        await self._update(inter)


async def paginate(pages: list[Any], interaction: discord.Interaction[Any], **kwargs: Any) -> discord.WebhookMessage | None:
    """Отправить пагинатор как ответ на взаимодействие (в едином стиле)."""
    paginator = Paginator(pages, interaction.user)
    return await send(interaction, view=paginator.build(), **kwargs)
