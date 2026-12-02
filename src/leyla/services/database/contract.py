"""Контракт доступа к данным: типизированная прослойка над MongoDB.

Единственное место проекта, знающее про драйвер (motor): остальной код
работает только с :class:`Collection` и JSON-типами. Методы — ровно те
шесть операций, которые реально использует бот.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Mapping
from datetime import datetime
from typing import Any, TypeAlias, cast

from motor.motor_asyncio import AsyncIOMotorCollection

JSON: TypeAlias = "bool | int | float | str | datetime | list[JSON] | dict[str, JSON] | None"

Document: TypeAlias = dict[str, JSON]

_MotorCollection = AsyncIOMotorCollection[dict[str, Any]]


class Collection:
    """Коллекция с минимальным контрактом запросов."""

    def __init__(self, collection: _MotorCollection) -> None:
        self._collection = collection

    async def find_one(self, query: Mapping[str, JSON]) -> Document | None:
        """Найти один документ или вернуть ``None``."""
        return cast("Document | None", await self._collection.find_one(query))

    async def find(self, query: Mapping[str, JSON] | None = None) -> AsyncIterator[Document]:
        """Итерироваться по всем подходящим документам (без query — по всем)."""
        async for document in self._collection.find(query or {}):
            yield cast("Document", document)

    async def update_one(
        self,
        query: Mapping[str, JSON],
        update: Mapping[str, JSON],
        *,
        upsert: bool = False,
    ) -> None:
        """Обновить первый подходящий документ (``upsert=True`` — создать, если нет)."""
        await self._collection.update_one(query, update, upsert=upsert)

    async def insert_one(self, document: Document) -> None:
        """Вставить документ."""
        await self._collection.insert_one(document)

    async def delete_one(self, query: Mapping[str, JSON]) -> None:
        """Удалить первый подходящий документ."""
        await self._collection.delete_one(query)

    async def count_documents(self, query: Mapping[str, JSON]) -> int:
        """Количество подходящих документов."""
        return int(await self._collection.count_documents(query))
