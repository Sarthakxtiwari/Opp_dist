from __future__ import annotations

import logging
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.heap.territory_heap_registry import TerritoryHeapRegistry
from app.models.enums import OpportunityStatus
from app.models.opportunity import Opportunity
from app.repositories import opportunity_repo
from app.schemas.opportunity import OpportunityIngest
from app.services import distribution_service

logger = logging.getLogger(__name__)


async def ingest(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    payload: OpportunityIngest,
) -> Opportunity:
    """Idempotent upsert keyed on external_id (§4.1)."""
    existing = await opportunity_repo.get_by_external_id(session, payload.external_id)
    if existing is not None:
        return await _apply_update(session, registry, existing, payload)

    opportunity = Opportunity(
        external_id=payload.external_id,
        territory_id=payload.territory_id,
        predicted_class=payload.predicted_class,
        revenue=payload.revenue,
        commission_rate=payload.commission_rate,
        status=OpportunityStatus.POOLED,
    )
    if payload.revenue is not None:
        opportunity.commission = distribution_service.compute_commission(
            payload.revenue, payload.commission_rate
        )
    session.add(opportunity)
    await session.commit()

    if opportunity.commission is not None:
        await distribution_service.distribute(session, registry, opportunity)
    return opportunity


async def _apply_update(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    opportunity: Opportunity,
    payload: OpportunityIngest,
) -> Opportunity:
    """Re-ingest of a known external_id: route each changed field to its own rule."""
    if payload.predicted_class is not opportunity.predicted_class:
        await distribution_service.flip_predicted_class(
            session, registry, opportunity, payload.predicted_class
        )

    if payload.revenue is not None and (
        payload.revenue != opportunity.revenue
        or payload.commission_rate != opportunity.commission_rate
    ):
        await distribution_service.set_revenue(
            session, registry, opportunity, payload.revenue, payload.commission_rate
        )
    return opportunity


async def set_revenue(
    session: AsyncSession,
    registry: TerritoryHeapRegistry,
    opportunity: Opportunity,
    revenue: Decimal,
    commission_rate: Decimal,
) -> Opportunity:
    return await distribution_service.set_revenue(
        session, registry, opportunity, revenue, commission_rate
    )
