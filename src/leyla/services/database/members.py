"""Профили и состояние участников."""

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .contract import Collection


class Members:
    """Участники: уровни, значки, анкеты (bio/возраст/пол), AFK-статусы."""

    def __init__(self, database: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.levels = Collection(database.get_collection("levels"))
        self.badges = Collection(database.get_collection("badges"))
        self.bio = Collection(database.get_collection("bio"))
        self.age = Collection(database.get_collection("age"))
        self.gender = Collection(database.get_collection("gender"))
        self.afk = Collection(database.get_collection("afk"))
