from typing import Optional

import aiohttp

__all__ = ['get_image']
__base = 'https://api.waifu.pics'


async def get_image(type: str, category: str, session: Optional[aiohttp.ClientSession] = None):
    # Сессию нельзя создавать при импорте: discord.py запускает бота в новом event loop (asyncio.run)
    if session is not None:
        async with session.get(f'{__base}/{type}/{category}') as response:
            return (await response.json()).get('url')

    async with aiohttp.ClientSession() as new_session:
        async with new_session.get(f'{__base}/{type}/{category}') as response:
            return (await response.json()).get('url')
