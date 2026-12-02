"""Брачная система."""

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .contract import Collection


class Marriages:
    """Свадьбы и заявки."""

    def __init__(self, database: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.marry = Collection(database.get_collection("marry"))
        self.marries = Collection(database.get_collection("marries"))
