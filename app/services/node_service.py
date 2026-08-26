from __future__ import annotations

import logging
import statistics
import uuid
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.heap.territory_heap_registry import TerritoryHeapRegistry
from app.models.enums import OpportunityStatus, TransactionReason
from app.models.node import Node
from app.repositories import node_repo, opportunity_repo, transaction_repo
from app.services import distribution_service
from app.services.distribution_service import NoActiveNodesError

logger = logging.getLogger(__name__)


def _median(values: list[Decimal]) -> Decimal:
    if not values:
        return Decimal("0.00")
    return Decimal(statistics.median(values)).quantize(Decimal("0.01"))


async def create_node(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    *,
    name: str,
    territory_id: uuid.UUID,
) -> Node:
    """Seed a new node at the territory median so it isn't immediately flooded (§4.4)."""
    peers = await node_repo.list_active_in_territory(session, territory_id)
    won_seed = _median([p.gained_commission_won for p in peers])
    lost_seed = _median([p.gained_commission_lost for p in peers])

    node = Node(
        name=name,
        territory_id=territory_id,
        gained_commission_won=won_seed,
        gained_commission_lost=lost_seed,
        seed_commission_won=won_seed,
        seed_commission_lost=lost_seed,
        is_active=True,
    )
    session.add(node)
    await session.commit()

    registry.add_node(territory_id, node.id, won_seed, lost_seed)
    logger.info(
        "node created id=%s territory=%s seeded won=%s lost=%s from %d peers",
        node.id,
        territory_id,
        won_seed,
        lost_seed,
        len(peers),
    )
    return node


async def delete_node(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    node: Node,
) -> list[uuid.UUID]:
    """Soft-delete a node and redistribute its opportunities within the territory (§4.5).

    Each opportunity is unassigned and redistributed in its own transaction rather than
    one long-held transaction across N heap operations.
    """
    node.is_active = False
    await session.commit()
    registry.remove_node(node.territory_id, node.id)

    opportunities = await opportunity_repo.list_assigned_to_node(session, node.id)
    reassigned: list[uuid.UUID] = []

    for opportunity in opportunities:
        commission = opportunity.commission
        track = opportunity.predicted_class
        field = distribution_service.COMMISSION_FIELD[track]

        locked = await node_repo.get_for_update(session, node.id)
        setattr(locked, field, getattr(locked, field) - commission)
        opportunity.assigned_node_id = None
        opportunity.status = OpportunityStatus.POOLED
        transaction_repo.record(
            session,
            opportunity_id=opportunity.id,
            node_id=node.id,
            territory_id=opportunity.territory_id,
            track=track,
            commission_delta=-commission,
            reason=TransactionReason.NODE_DELETED_REASSIGNMENT,
        )
        await session.commit()

        try:
            await distribution_service.distribute(
                session,
                registry,
                opportunity,
                reason=TransactionReason.NODE_DELETED_REASSIGNMENT,
            )
            reassigned.append(opportunity.id)
        except NoActiveNodesError:
            logger.warning(
                "opportunity=%s left POOLED: territory %s has no remaining active nodes",
                opportunity.id,
                opportunity.territory_id,
            )

    logger.info(
        "node deleted id=%s: %d/%d opportunities redistributed",
        node.id,
        len(reassigned),
        len(opportunities),
    )
    return reassigned
