from typing import Any

import discord

from leyla.tools import ui


class Embeds:
    """Единый стиль сообщений бота (Components V2).

    ``simple`` сохраняет семантику эмбедов, но возвращает
    :class:`discord.ui.LayoutView` в стиле из ``Tools.ui`` —
    отправлять через ``view=`` (или хелпер ``Tools.interactions.send``).
    """

    def __init__(self, default_color: int | discord.Colour = ui.ACCENT_COLOR) -> None:
        self.default_color = default_color

    async def simple(
        self,
        interaction: Any = None,
        image: str | None = None,
        thumbnail: str | None = None,
        footer: Any = None,
        fields: list[Any] | None = None,
        color: int | discord.Colour | bool | None = None,
        author: Any = None,
        **kwargs: Any,
    ) -> discord.ui.LayoutView:
        """Собрать сообщение: ``title``/``description``/``url`` — kwargs, как у Embed."""
        del interaction, author  # исторические параметры, в CV2 не используются
        return ui.message(
            title=kwargs.pop("title", None),
            description=kwargs.pop("description", None),
            url=kwargs.pop("url", None),
            fields=fields,
            image=image,
            thumbnail=thumbnail,
            footer=footer,
            color=self.default_color if color is None else color,
        )
