from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.heap.territory_heap_registry import TerritoryHeapRegistry
from app.models.enums import OpportunityStatus, PredictedClass, TransactionReason
from app.models.opportunity import Opportunity
from app.repositories import node_repo, transaction_repo

logger = logging.getLogger(__name__)

COMMISSION_FIELD = {
    PredictedClass.WON: "gained_commission_won",
    PredictedClass.LOST: "gained_commission_lost",
}


class NoActiveNodesError(Exception):
    """Territory has no active node to distribute to; the opportunity stays POOLED."""


def compute_commission(revenue: Decimal, commission_rate: Decimal) -> Decimal:
    return (Decimal(revenue) * Decimal(commission_rate)).quantize(Decimal("0.01"))


async def distribute(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    opportunity: Opportunity,
    *,
    reason: TransactionReason = TransactionReason.INITIAL_ASSIGNMENT,
) -> Opportunity:
    """Assign a POOLED opportunity with a commission to the min-commission node (§3.3)."""
    if opportunity.status is OpportunityStatus.DISTRIBUTED:
        raise ValueError("opportunity is already distributed")
    if opportunity.commission is None:
        raise ValueError("opportunity has no commission to distribute")

    track = opportunity.predicted_class
    heap = registry.get(opportunity.territory_id, track)
    if len(heap) == 0:
        raise NoActiveNodesError(
            f"territory {opportunity.territory_id} has no active nodes"
        )

    target_node_id = heap.peek_min()
    commission = opportunity.commission

    node = await node_repo.get_for_update(session, target_node_id)
    if node is None or not node.is_active:
        raise NoActiveNodesError(f"node {target_node_id} is no longer active")

    field = COMMISSION_FIELD[track]
    setattr(node, field, getattr(node, field) + commission)
    opportunity.assigned_node_id = node.id
    opportunity.status = OpportunityStatus.DISTRIBUTED
    transaction_repo.record(
        session,
        opportunity_id=opportunity.id,
        node_id=node.id,
        territory_id=opportunity.territory_id,
        track=track,
        commission_delta=commission,
        reason=reason,
    )
    await session.commit()

    heap.increment(node.id, commission)
    logger.info(
        "distributed opportunity=%s commission=%s -> node=%s track=%s reason=%s",
        opportunity.id,
        commission,
        node.id,
        track.value,
        reason.value,
    )
    return opportunity


async def set_revenue(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    opportunity: Opportunity,
    revenue: Decimal,
    commission_rate: Decimal,
) -> Opportunity:
    """Set or revise revenue (§4.2). Distributes on first revenue; otherwise updates in place."""
    new_commission = compute_commission(revenue, commission_rate)

    if opportunity.status is OpportunityStatus.POOLED:
        opportunity.revenue = Decimal(revenue)
        opportunity.commission_rate = Decimal(commission_rate)
        opportunity.commission = new_commission
        await session.flush()
        return await distribute(session, registry, opportunity)

    return await _revise_commission_in_place(
        session, registry, opportunity, revenue, commission_rate, new_commission
    )


async def _revise_commission_in_place(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    opportunity: Opportunity,
    revenue: Decimal,
    commission_rate: Decimal,
    new_commission: Decimal,
) -> Opportunity:
    """Revenue revised while DISTRIBUTED: same node keeps it, only the delta moves (§4.2)."""
    delta = new_commission - opportunity.commission
    track = opportunity.predicted_class
    node = await node_repo.get_for_update(session, opportunity.assigned_node_id)

    opportunity.revenue = Decimal(revenue)
    opportunity.commission_rate = Decimal(commission_rate)
    opportunity.commission = new_commission
    field = COMMISSION_FIELD[track]
    setattr(node, field, getattr(node, field) + delta)
    transaction_repo.record(
        session,
        opportunity_id=opportunity.id,
        node_id=node.id,
        territory_id=opportunity.territory_id,
        track=track,
        commission_delta=delta,
        reason=TransactionReason.COMMISSION_REVISED,
    )
    await session.commit()

    registry.get(opportunity.territory_id, track).increment(node.id, delta)
    logger.info(
        "revised commission opportunity=%s delta=%s node=%s track=%s",
        opportunity.id,
        delta,
        node.id,
        track.value,
    )
    return opportunity


async def flip_predicted_class(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    opportunity: Opportunity,
    new_class: PredictedClass,
) -> Opportunity:
    """Move an opportunity between WON/LOST tracks (§4.3). The node never changes."""
    old_class = opportunity.predicted_class
    if old_class is new_class:
        return opportunity

    if opportunity.status is OpportunityStatus.POOLED:
        opportunity.predicted_class = new_class
        await session.commit()
        return opportunity

    commission = opportunity.commission
    node = await node_repo.get_for_update(session, opportunity.assigned_node_id)

    opportunity.predicted_class = new_class
    old_field, new_field = COMMISSION_FIELD[old_class], COMMISSION_FIELD[new_class]
    setattr(node, old_field, getattr(node, old_field) - commission)
    setattr(node, new_field, getattr(node, new_field) + commission)
    for track, delta in ((old_class, -commission), (new_class, commission)):
        transaction_repo.record(
            session,
            opportunity_id=opportunity.id,
            node_id=node.id,
            territory_id=opportunity.territory_id,
            track=track,
            commission_delta=delta,
            reason=TransactionReason.CLASS_FLIPPED,
        )
    await session.commit()

    registry.get(opportunity.territory_id, old_class).increment(node.id, -commission)
    registry.get(opportunity.territory_id, new_class).increment(node.id, commission)
    logger.info(
        "flipped opportunity=%s %s -> %s node=%s commission=%s",
        opportunity.id,
        old_class.value,
        new_class.value,
        node.id,
        commission,
    )
    return opportunity
