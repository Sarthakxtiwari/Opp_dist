import statistics
from decimal import Decimal

import pytest
from sqlalchemy import select

from app.models.distribution_transaction import DistributionTransaction
from app.models.enums import OpportunityStatus, PredictedClass, TransactionReason
from app.services import distribution_service
from app.services.distribution_service import NoActiveNodesError
from tests.integration.conftest import D


async def ledger(session):
    return list((await session.execute(select(DistributionTransaction))).scalars())


async def test_first_revenue_assigns_to_min_node(
    session, registry, make_node, make_opportunity, territory
):
    a = await make_node("a")
    b = await make_node("b")
    opp = await make_opportunity("SF-1", PredictedClass.WON)

    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    assert opp.status is OpportunityStatus.DISTRIBUTED
    assert opp.commission == D("100.00")
    assert opp.assigned_node_id == a.id
    assert a.gained_commission_won == D("100.00")
    assert b.gained_commission_won == D("0")
    assert registry.get(territory.id, PredictedClass.WON).value_of(a.id) == D("100.00")

    rows = await ledger(session)
    assert len(rows) == 1
    assert rows[0].reason is TransactionReason.INITIAL_ASSIGNMENT
    assert rows[0].commission_delta == D("100.00")
    assert rows[0].track is PredictedClass.WON


async def test_successive_opportunities_alternate_to_the_lagging_node(
    session, registry, make_node, make_opportunity
):
    a = await make_node("a")
    b = await make_node("b")

    assignments = []
    for i in range(4):
        opp = await make_opportunity(f"SF-{i}", PredictedClass.WON)
        await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))
        assignments.append(opp.assigned_node_id)

    assert assignments == [a.id, b.id, a.id, b.id]
    assert a.gained_commission_won == b.gained_commission_won == D("200.00")


async def test_distribution_minimizes_variance_over_varied_commissions(
    session, registry, make_node, make_opportunity
):
    nodes = [await make_node(f"n{i}") for i in range(3)]
    revenues = [500, 900, 200, 1300, 700, 400, 1100, 600]

    for i, rev in enumerate(revenues):
        opp = await make_opportunity(f"SF-{i}", PredictedClass.WON)
        await distribution_service.set_revenue(session, registry, opp, D(rev), D("0.1"))

    totals = [float(n.gained_commission_won) for n in nodes]
    assert sum(totals) == pytest.approx(sum(revenues) * 0.1)
    # Greedy min-first keeps the spread far below the largest single commission.
    assert max(totals) - min(totals) <= max(revenues) * 0.1


async def test_won_and_lost_tracks_are_independent(
    session, registry, make_node, make_opportunity, territory
):
    a = await make_node("a")
    b = await make_node("b")

    won = await make_opportunity("SF-WON", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, won, D(1000), D("0.1"))
    lost = await make_opportunity("SF-LOST", PredictedClass.LOST)
    await distribution_service.set_revenue(session, registry, lost, D(2000), D("0.1"))

    # A WON assignment must not push a node down the LOST heap.
    assert won.assigned_node_id == a.id
    assert lost.assigned_node_id == a.id
    assert a.gained_commission_won == D("100.00")
    assert a.gained_commission_lost == D("200.00")
    assert b.gained_commission_won == D("0")


async def test_revenue_revised_while_pooled_does_not_touch_heap(
    session, registry, make_node, make_opportunity, territory
):
    await make_node("a")
    opp = await make_opportunity("SF-1", PredictedClass.WON)
    opp.revenue = D(500)
    opp.commission_rate = D("0.1")
    opp.commission = D("50.00")
    await session.commit()

    # Still POOLED with a commission set: distribute() is what moves it.
    assert opp.status is OpportunityStatus.POOLED
    assert not await ledger(session)


async def test_revenue_revised_after_distribution_keeps_same_node(
    session, registry, make_node, make_opportunity, territory
):
    a = await make_node("a")
    b = await make_node("b")
    opp = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    await distribution_service.set_revenue(session, registry, opp, D(5000), D("0.1"))

    assert opp.assigned_node_id == a.id  # not reassigned despite no longer being min
    assert opp.commission == D("500.00")
    assert a.gained_commission_won == D("500.00")
    assert b.gained_commission_won == D("0")
    assert registry.get(territory.id, PredictedClass.WON).value_of(a.id) == D("500.00")

    rows = await ledger(session)
    assert [r.reason for r in rows] == [
        TransactionReason.INITIAL_ASSIGNMENT,
        TransactionReason.COMMISSION_REVISED,
    ]
    assert rows[1].commission_delta == D("400.00")


async def test_revenue_revised_downward_applies_negative_delta(
    session, registry, make_node, make_opportunity
):
    a = await make_node("a")
    opp = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    await distribution_service.set_revenue(session, registry, opp, D(200), D("0.1"))

    assert a.gained_commission_won == D("20.00")
    rows = await ledger(session)
    assert rows[-1].commission_delta == D("-80.00")


async def test_class_flip_while_pooled_only_changes_the_field(
    session, registry, make_node, make_opportunity
):
    await make_node("a")
    opp = await make_opportunity("SF-1", PredictedClass.WON)

    await distribution_service.flip_predicted_class(
        session, registry, opp, PredictedClass.LOST
    )

    assert opp.predicted_class is PredictedClass.LOST
    assert opp.status is OpportunityStatus.POOLED
    assert not await ledger(session)


async def test_class_flip_while_distributed_moves_buckets_on_same_node(
    session, registry, make_node, make_opportunity, territory
):
    a = await make_node("a")
    opp = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    await distribution_service.flip_predicted_class(
        session, registry, opp, PredictedClass.LOST
    )

    assert opp.assigned_node_id == a.id
    assert a.gained_commission_won == D("0.00")
    assert a.gained_commission_lost == D("100.00")
    assert registry.get(territory.id, PredictedClass.WON).value_of(a.id) == D("0.00")
    assert registry.get(territory.id, PredictedClass.LOST).value_of(a.id) == D("100.00")

    flips = [r for r in await ledger(session) if r.reason is TransactionReason.CLASS_FLIPPED]
    assert len(flips) == 2
    assert sorted(r.commission_delta for r in flips) == [D("-100.00"), D("100.00")]


async def test_flip_to_same_class_is_a_noop(session, registry, make_node, make_opportunity):
    await make_node("a")
    opp = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    await distribution_service.flip_predicted_class(
        session, registry, opp, PredictedClass.WON
    )

    assert len(await ledger(session)) == 1


async def test_territory_with_no_active_nodes_rejects_distribution(
    session, registry, make_opportunity
):
    opp = await make_opportunity("SF-1", PredictedClass.WON)
    with pytest.raises(NoActiveNodesError):
        await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))
    assert opp.status is OpportunityStatus.POOLED


async def test_distribution_is_scoped_to_the_opportunitys_territory(
    session, registry, make_node, make_opportunity, territory
):
    from app.models.territory import Territory

    other = Territory(name="other")
    session.add(other)
    await session.commit()
    foreign = await make_node("foreign", territory_id=other.id)
    local = await make_node("local")

    opp = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    assert opp.assigned_node_id == local.id
    assert foreign.gained_commission_won == D("0")


async def test_already_distributed_opportunity_cannot_be_redistributed(
    session, registry, make_node, make_opportunity
):
    await make_node("a")
    opp = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    with pytest.raises(ValueError):
        await distribution_service.distribute(session, registry, opp)


async def test_commission_rate_is_per_opportunity(
    session, registry, make_node, make_opportunity
):
    a = await make_node("a")
    b = await make_node("b")

    first = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, first, D(1000), D("0.05"))
    second = await make_opportunity("SF-2", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, second, D(1000), D("0.2"))

    assert first.commission == D("50.00")
    assert second.commission == D("200.00")
    assert a.gained_commission_won == D("50.00")
    assert b.gained_commission_won == D("200.00")
