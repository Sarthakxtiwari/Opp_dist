import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.enums import OpportunityStatus
from app.models.opportunity import Opportunity


async def get(session: AsyncSession, opportunity_id: uuid.UUID) -> Opportunity | None:
    return await session.get(Opportunity, opportunity_id)


async def get_by_external_id(session: AsyncSession, external_id: str) -> Opportunity | None:
    stmt = select(Opportunity).where(Opportunity.external_id == external_id)
    return (await session.execute(stmt)).scalar_one_or_none()


async def list_assigned_to_node(
    session: AsyncSession, node_id: uuid.UUID
) -> list[Opportunity]:
    """Assigned opportunities, highest commission first (§4.6 ordering)."""
    stmt = (
        select(Opportunity)
        .where(
            Opportunity.assigned_node_id == node_id,
            Opportunity.status == OpportunityStatus.DISTRIBUTED,
        )
        .order_by(Opportunity.commission.desc())
    )
    return list((await session.execute(stmt)).scalars())
