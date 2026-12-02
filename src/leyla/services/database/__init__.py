"""Типизированная прослойка над MongoDB, разбитая по доменам.

Фасад :class:`Database` собирает домены (guilds, members, moderation,
marriages, economy, games); каждый домен открывает свои коллекции как
:class:`~services.database.contract.Collection`. Драйвер (motor) не
утекает наружу дальше ``contract``.
"""

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .contract import JSON, Collection, Document
from .economy import Economy
from .games import Games
from .guilds import Guilds
from .marriages import Marriages
from .members import Members
from .moderation import Moderation

__all__ = ["JSON", "Collection", "Database", "Document"]


class Database:
    """Фасад базы данных: доступ к коллекциям по доменам."""

    def __init__(self, database: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.guilds = Guilds(database)
        self.members = Members(database)
        self.moderation = Moderation(database)
        self.marriages = Marriages(database)
        self.economy = Economy(database)
        self.games = Games(database)
