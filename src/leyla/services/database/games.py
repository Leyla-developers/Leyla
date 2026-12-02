"""Игровые данные."""

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .contract import Collection


class Games:
    """Игры и интеграции: словесная игра, рулетка, cookies Genshin."""

    def __init__(self, database: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.word_game = Collection(database.get_collection("word_game"))
        self.russian_roulette = Collection(database.get_collection("russian_roulette"))
        self.genshin_cookie = Collection(database.get_collection("genshin_cookie"))
