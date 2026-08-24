import uuid
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.distribution_transaction import DistributionTransaction
from app.models.enums import PredictedClass, TransactionReason


def record(
    session: AsyncSession,
    *,
    opportunity_id: uuid.UUID,
    node_id: uuid.UUID,
    territory_id: uuid.UUID,
    track: PredictedClass,
    commission_delta: Decimal,
    reason: TransactionReason,
) -> DistributionTransaction:
    txn = DistributionTransaction(
        opportunity_id=opportunity_id,
        node_id=node_id,
        territory_id=territory_id,
        track=track,
        commission_delta=commission_delta,
        reason=reason,
    )
    session.add(txn)
    return txn


async def ledger_totals(
    session: AsyncSession,
) -> dict[tuple[uuid.UUID, PredictedClass], Decimal]:
    stmt = select(
        DistributionTransaction.node_id,
        DistributionTransaction.track,
        func.coalesce(func.sum(DistributionTransaction.commission_delta), 0),
    ).group_by(DistributionTransaction.node_id, DistributionTransaction.track)
    return {
        (node_id, track): Decimal(total)
        for node_id, track, total in (await session.execute(stmt)).all()
    }
