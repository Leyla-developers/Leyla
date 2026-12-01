"""Модерация: предупреждения, лимиты, чёрные списки."""

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .contract import Collection


class Moderation:
    """Предупреждения и лимиты, jail и чёрный список ссылок."""

    def __init__(self, database: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.warns = Collection(database.get_collection("warns"))
        self.warn_limit = Collection(database.get_collection("warn_limit"))
        self.jail = Collection(database.get_collection("jail"))
        self.links = Collection(database.get_collection("links"))
