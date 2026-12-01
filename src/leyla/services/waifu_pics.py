from typing import cast

import aiohttp

__all__ = ["get_image"]
__base = "https://api.waifu.pics"


async def get_image(type: str, category: str, session: aiohttp.ClientSession) -> str | None:
    async with session.get(f"{__base}/{type}/{category}") as response:
        data = cast("dict[str, str]", await response.json())

    return data.get("url")
