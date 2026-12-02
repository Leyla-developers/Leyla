"""Экономика."""

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .contract import Collection


class Economy:
    """Балансы и транзакции."""

    def __init__(self, database: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.economic = Collection(database.get_collection("economic"))
