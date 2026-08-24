from decimal import Decimal

from app.heap.territory_heap_registry import TerritoryHeapRegistry
from app.models.enums import PredictedClass
from app.services import distribution_service, node_service
from tests.integration.conftest import D


async def test_rebuild_restores_heap_from_node_balances(
    session, registry, make_node, make_opportunity, territory
):
    a = await make_node("a")
    b = await make_node("b")
    for i, rev in enumerate([1000, 3000]):
        opp = await make_opportunity(f"SF-{i}", PredictedClass.WON)
        await distribution_service.set_revenue(session, registry, opp, D(rev), D("0.1"))

    fresh = TerritoryHeapRegistry()
    await fresh.rebuild(session)

    won = fresh.get(territory.id, PredictedClass.WON)
    assert won.snapshot() == {a.id: a.gained_commission_won, b.id: b.gained_commission_won}
    assert won.value_of(won.peek_min()) == min(
        a.gained_commission_won, b.gained_commission_won
    )


async def test_rebuild_after_crash_between_commit_and_heap_update(
    session, registry, make_node, make_opportunity, territory
):
    """The DB commit lands first, so a crash before heap.increment self-heals (§3.3)."""
    a = await make_node("a")
    b = await make_node("b")
    opp = await make_opportunity("SF-0", PredictedClass.WON)

    # Simulate the crash: do the transactional half by hand, skip the heap mutation.
    opp.revenue, opp.commission_rate = D(1000), D("0.1")
    opp.commission = D("100.00")
    a.gained_commission_won = D("100.00")
    await session.commit()

    stale = registry.get(territory.id, PredictedClass.WON)
    assert stale.value_of(a.id) == D("0")  # heap is now wrong

    rebuilt = TerritoryHeapRegistry()
    await rebuilt.rebuild(session)

    won = rebuilt.get(territory.id, PredictedClass.WON)
    assert won.value_of(a.id) == D("100.00")
    assert won.peek_min() == b.id


async def test_rebuild_excludes_inactive_nodes(
    session, registry, make_node, make_opportunity, territory
):
    doomed = await make_node("doomed")
    survivor = await make_node("survivor")
    opp = await make_opportunity("SF-0", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))
    await node_service.delete_node(session, registry, doomed)

    fresh = TerritoryHeapRegistry()
    await fresh.rebuild(session)

    won = fresh.get(territory.id, PredictedClass.WON)
    assert doomed.id not in won
    assert survivor.id in won


async def test_rebuild_keeps_territories_and_tracks_separate(
    session, registry, make_node, make_opportunity, territory
):
    from app.models.territory import Territory

    other = Territory(name="other")
    session.add(other)
    await session.commit()
    foreign = await node_service.create_node(
        session, registry, name="foreign", territory_id=other.id
    )
    local = await make_node("local")

    lost = await make_opportunity("SF-L", PredictedClass.LOST)
    await distribution_service.set_revenue(session, registry, lost, D(2000), D("0.1"))

    fresh = TerritoryHeapRegistry()
    await fresh.rebuild(session)

    assert fresh.get(territory.id, PredictedClass.LOST).value_of(local.id) == D("200.00")
    assert fresh.get(territory.id, PredictedClass.WON).value_of(local.id) == D("0")
    assert local.id not in fresh.get(other.id, PredictedClass.LOST)
    assert fresh.get(other.id, PredictedClass.LOST).value_of(foreign.id) == D("0")


async def test_rebuild_is_idempotent(session, registry, make_node, make_opportunity, territory):
    a = await make_node("a")
    opp = await make_opportunity("SF-0", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    await registry.rebuild(session)
    first = registry.get(territory.id, PredictedClass.WON).snapshot()
    await registry.rebuild(session)

    assert registry.get(territory.id, PredictedClass.WON).snapshot() == first
    assert first == {a.id: D("100.00")}
