from decimal import Decimal

from sqlalchemy import select

from app.models.distribution_transaction import DistributionTransaction
from app.models.enums import OpportunityStatus, PredictedClass, TransactionReason
from app.models.territory import Territory
from app.services import distribution_service, node_service
from tests.integration.conftest import D


async def test_first_node_in_empty_territory_seeds_at_zero(session, registry, territory):
    node = await node_service.create_node(
        session, registry, name="first", territory_id=territory.id
    )
    assert node.gained_commission_won == D("0")
    assert node.gained_commission_lost == D("0")
    assert registry.get(territory.id, PredictedClass.WON).value_of(node.id) == D("0")


async def test_new_node_seeds_at_median_of_active_peers(
    session, registry, make_node, make_opportunity, territory
):
    a = await make_node("a")
    b = await make_node("b")
    c = await make_node("c")
    for i, rev in enumerate([1000, 3000, 5000]):
        opp = await make_opportunity(f"SF-{i}", PredictedClass.WON)
        await distribution_service.set_revenue(session, registry, opp, D(rev), D("0.1"))

    balances = sorted(
        [a.gained_commission_won, b.gained_commission_won, c.gained_commission_won]
    )
    newcomer = await node_service.create_node(
        session, registry, name="d", territory_id=territory.id
    )

    assert newcomer.gained_commission_won == balances[1]
    assert newcomer.seed_commission_won == balances[1]
    assert registry.get(territory.id, PredictedClass.WON).value_of(newcomer.id) == balances[1]


async def test_median_seeding_is_per_track(session, registry, make_node, make_opportunity, territory):
    a = await make_node("a")
    won = await make_opportunity("SF-W", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, won, D(1000), D("0.1"))
    lost = await make_opportunity("SF-L", PredictedClass.LOST)
    await distribution_service.set_revenue(session, registry, lost, D(4000), D("0.1"))

    newcomer = await node_service.create_node(
        session, registry, name="b", territory_id=territory.id
    )

    assert newcomer.gained_commission_won == D("100.00")
    assert newcomer.gained_commission_lost == D("400.00")


async def test_seeded_node_is_not_immediately_flooded(
    session, registry, make_node, make_opportunity, territory
):
    a = await make_node("a")
    opp = await make_opportunity("SF-0", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(10000), D("0.1"))

    newcomer = await node_service.create_node(
        session, registry, name="b", territory_id=territory.id
    )
    # Seeded at the median (a's 1000), so it ties rather than sitting at the bottom.
    assert newcomer.gained_commission_won == D("1000.00")

    follow_up = await make_opportunity("SF-1", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, follow_up, D(100), D("0.1"))
    assert follow_up.assigned_node_id == a.id  # tie broken by insertion order


async def test_node_deletion_redistributes_its_opportunities(
    session, registry, make_node, make_opportunity, territory
):
    doomed = await make_node("doomed")
    survivor = await make_node("survivor")

    opps = []
    for i, rev in enumerate([1000, 2000]):
        opp = await make_opportunity(f"SF-{i}", PredictedClass.WON)
        await distribution_service.set_revenue(session, registry, opp, D(rev), D("0.1"))
        opps.append(opp)
    # doomed holds SF-0 (100), survivor holds SF-1 (200)
    assert opps[0].assigned_node_id == doomed.id

    reassigned = await node_service.delete_node(session, registry, doomed)

    assert reassigned == [opps[0].id]
    assert doomed.is_active is False
    assert doomed.gained_commission_won == D("0.00")
    assert opps[0].assigned_node_id == survivor.id
    assert opps[0].status is OpportunityStatus.DISTRIBUTED
    assert survivor.gained_commission_won == D("300.00")
    assert doomed.id not in registry.get(territory.id, PredictedClass.WON)


async def test_deletion_redistributes_in_descending_commission_order(
    session, registry, make_node, make_opportunity, territory
):
    doomed = await node_service.create_node(
        session, registry, name="doomed", territory_id=territory.id
    )
    for i, rev in enumerate([1000, 5000, 3000]):
        opp = await make_opportunity(f"SF-{i}", PredictedClass.WON)
        await distribution_service.set_revenue(session, registry, opp, D(rev), D("0.1"))

    a = await node_service.create_node(session, registry, name="a", territory_id=territory.id)
    b = await node_service.create_node(session, registry, name="b", territory_id=territory.id)
    a.gained_commission_won = a.seed_commission_won = D("0")
    b.gained_commission_won = b.seed_commission_won = D("0")
    await session.commit()
    await registry.rebuild(session)

    await node_service.delete_node(session, registry, doomed)

    # Commissions 500/300/100 into two empty nodes. Descending order yields
    # {500, 300+100}; ascending would yield {100+500, 300} — a wider spread.
    assert sorted([a.gained_commission_won, b.gained_commission_won]) == [
        D("400.00"),
        D("500.00"),
    ]


async def test_deletion_only_redistributes_within_the_same_territory(
    session, registry, make_node, make_opportunity, territory
):
    other = Territory(name="other")
    session.add(other)
    await session.commit()
    foreign = await make_node("foreign", territory_id=other.id)

    doomed = await make_node("doomed")
    survivor = await make_node("survivor")
    opp = await make_opportunity("SF-0", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))
    assert opp.assigned_node_id == doomed.id

    await node_service.delete_node(session, registry, doomed)

    assert opp.assigned_node_id == survivor.id
    assert foreign.gained_commission_won == D("0")


async def test_deleting_last_node_leaves_opportunities_pooled(
    session, registry, make_node, make_opportunity
):
    only = await make_node("only")
    opp = await make_opportunity("SF-0", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    reassigned = await node_service.delete_node(session, registry, only)

    assert reassigned == []
    assert opp.status is OpportunityStatus.POOLED
    assert opp.assigned_node_id is None
    assert opp.commission == D("100.00")  # commission survives for later redistribution


async def test_deletion_moves_both_tracks(session, registry, make_node, make_opportunity):
    doomed = await make_node("doomed")
    survivor = await make_node("survivor")

    won = await make_opportunity("SF-W", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, won, D(1000), D("0.1"))
    lost = await make_opportunity("SF-L", PredictedClass.LOST)
    await distribution_service.set_revenue(session, registry, lost, D(2000), D("0.1"))
    assert won.assigned_node_id == lost.assigned_node_id == doomed.id

    await node_service.delete_node(session, registry, doomed)

    assert won.assigned_node_id == survivor.id
    assert lost.assigned_node_id == survivor.id
    assert doomed.gained_commission_won == D("0.00")
    assert doomed.gained_commission_lost == D("0.00")
    assert survivor.gained_commission_won == D("100.00")
    assert survivor.gained_commission_lost == D("200.00")


async def test_deleted_node_keeps_its_ledger_history(
    session, registry, make_node, make_opportunity
):
    doomed = await make_node("doomed")
    await make_node("survivor")
    opp = await make_opportunity("SF-0", PredictedClass.WON)
    await distribution_service.set_revenue(session, registry, opp, D(1000), D("0.1"))

    await node_service.delete_node(session, registry, doomed)

    rows = (
        await session.execute(
            select(DistributionTransaction).where(
                DistributionTransaction.node_id == doomed.id
            )
        )
    ).scalars().all()
    assert len(rows) == 2  # the original assignment and its reversal
    assert sum(r.commission_delta for r in rows) == D("0.00")
