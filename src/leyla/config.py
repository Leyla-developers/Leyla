"""Конфигурация бота: подключение к базе через services.database."""

from functools import cache
from os import environ
from typing import Any

from dotenv import load_dotenv
from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from leyla.services.database import Database

load_dotenv()


@cache
def _connect(url: str, database_name: str) -> Database:
    """Одно подключение на URL за жизнь процесса — ``Config()`` дешёвый."""
    client: AsyncIOMotorClient[dict[str, Any]] = AsyncIOMotorClient(url)
    database: AsyncIOMotorDatabase[dict[str, Any]] = client[database_name]
    return Database(database)


class Config:
    """Точка доступа к данным бота."""

    DEFAULT_GUILD_COLOR = 0xA8A6F0

    def __init__(self) -> None:
        self.db = _connect(environ["DB"], "Leyla")
