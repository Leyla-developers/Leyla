"""Настройки и данные серверов."""

from typing import Any

from motor.motor_asyncio import AsyncIOMotorDatabase

from .contract import Collection


class Guilds:
    """Конфигурация гильдий: префиксы, логи, welcome-каналы, автомодерация."""

    def __init__(self, database: AsyncIOMotorDatabase[dict[str, Any]]) -> None:
        self.prefix = Collection(database.get_collection("prefix"))
        self.logs = Collection(database.get_collection("logs"))
        self.welcome = Collection(database.get_collection("welcome"))
        self.voice = Collection(database.get_collection("voice"))
        self.autoroles = Collection(database.get_collection("autoroles"))
        self.counter = Collection(database.get_collection("counter"))
        self.emojirole = Collection(database.get_collection("emojirole"))
        self.trigger = Collection(database.get_collection("trigger"))
        self.markov = Collection(database.get_collection("markov"))
        self.invites = Collection(database.get_collection("invites"))
        self.automod = Collection(database.get_collection("automod"))
        self.nsfw = Collection(database.get_collection("nsfw"))
        self.giveaway = Collection(database.get_collection("giveaway"))
        self.reminder = Collection(database.get_collection("reminder"))
