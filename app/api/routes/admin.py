from decimal import Decimal

from fastapi import APIRouter
from sqlalchemy import select

from app.api.deps import RegistryDep, SessionDep
from app.models.enums import PredictedClass
from app.models.node import Node
from app.repositories import transaction_repo
from app.services.distribution_service import COMMISSION_FIELD

SEED_FIELD = {
    PredictedClass.WON: "seed_commission_won",
    PredictedClass.LOST: "seed_commission_lost",
}

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/rebuild-heaps")
async def rebuild_heaps(session: SessionDep, registry: RegistryDep):
    await registry.rebuild(session)
    return {"status": "ok"}


@router.get("/consistency-check")
async def consistency_check(session: SessionDep, registry: RegistryDep):
    """Assert ledger sums and heap values both agree with node balances (§5.1 step 3)."""
    totals = await transaction_repo.ledger_totals(session)
    nodes = (await session.execute(select(Node))).scalars()
    drift = []

    for node in nodes:
        for track in PredictedClass:
            balance = getattr(node, COMMISSION_FIELD[track])
            seed = getattr(node, SEED_FIELD[track])
            ledger = totals.get((node.id, track), Decimal("0"))
            heap = registry.get(node.territory_id, track)
            heap_value = heap.value_of(node.id) if node.id in heap else None

            if ledger + seed != balance or (node.is_active and heap_value != balance):
                drift.append(
                    {
                        "node_id": str(node.id),
                        "track": track.value,
                        "node_balance": str(balance),
                        "ledger_total": str(ledger),
                        "median_seed": str(seed),
                        "heap_value": str(heap_value) if heap_value is not None else None,
                    }
                )

    return {"consistent": not drift, "drift": drift}
