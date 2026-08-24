from __future__ import annotations

import logging
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.heap.indexed_min_heap import IndexedMinHeap
from app.models.enums import PredictedClass
from app.models.node import Node

logger = logging.getLogger(__name__)


class TerritoryHeapRegistry:
    """In-memory (territory_id, track) -> IndexedMinHeap cache over node balances.

    Derived state: the DB is the source of truth, so this is rebuilt on startup
    and mutated only after the owning DB transaction commits.
    """

    def __init__(self) -> None:
        self._heaps: dict[tuple[uuid.UUID, PredictedClass], IndexedMinHeap] = {}

    def get(self, territory_id: uuid.UUID, track: PredictedClass) -> IndexedMinHeap:
        key = (territory_id, track)
        if key not in self._heaps:
            self._heaps[key] = IndexedMinHeap()
        return self._heaps[key]

    def add_node(
        self,
        territory_id: uuid.UUID,
        node_id: uuid.UUID,
        won_value: Decimal,
        lost_value: Decimal,
    ) -> None:
        self.get(territory_id, PredictedClass.WON).push(node_id, won_value)
        self.get(territory_id, PredictedClass.LOST).push(node_id, lost_value)

    def remove_node(self, territory_id: uuid.UUID, node_id: uuid.UUID) -> None:
        for track in PredictedClass:
            heap = self.get(territory_id, track)
            if node_id in heap:
                heap.remove(node_id)

    def active_node_count(self, territory_id: uuid.UUID) -> int:
        return len(self.get(territory_id, PredictedClass.WON))

    async def rebuild(self, session: AsyncSession) -> None:
        self._heaps.clear()
        nodes = (await session.execute(select(Node).where(Node.is_active.is_(True)))).scalars()
        count = 0
        for node in nodes:
            self.add_node(
                node.territory_id,
                node.id,
                node.gained_commission_won,
                node.gained_commission_lost,
            )
            count += 1
        logger.info(
            "heap registry rebuilt: %d active nodes across %d territory heaps",
            count,
            len(self._heaps),
        )


registry = TerritoryHeapRegistry()
