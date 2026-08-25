from __future__ import annotations

import statistics
import uuid
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.node import Node
from app.models.opportunity import Opportunity
from app.models.territory import Territory
from app.models.user import User, UserRole


def _territory_code(name: str) -> str:
    cleaned = "".join(ch for ch in name.upper() if ch.isalnum())
    return cleaned[:8] or "UNKNOWN"


def _commission_value(node: Node) -> Decimal:
    return node.gained_commission_won + node.gained_commission_lost


def _stats(values: list[Decimal]) -> tuple[Decimal, Decimal, Decimal, Decimal]:
    if not values:
        zero = Decimal("0")
        return zero, zero, zero, zero
    avg = sum(values) / Decimal(len(values))
    variance = (
        sum((value - avg) * (value - avg) for value in values) / Decimal(len(values))
        if len(values) > 1
        else Decimal("0")
    )
    std_dev = Decimal(str(statistics.pstdev([float(v) for v in values]))) if len(values) > 1 else Decimal("0")
    spread = max(values) - min(values)
    spread_pct = (spread / avg * Decimal("100")) if avg > 0 else Decimal("0")
    return avg, variance, std_dev, spread_pct


def _opportunity_view(opportunity: Opportunity) -> dict:
    win_probability = Decimal("0.7") if opportunity.predicted_class.value == "WON" else Decimal("0.3")
    revenue = opportunity.revenue if opportunity.revenue is not None else Decimal("0")
    return {
        "opportunity_id": str(opportunity.id),
        "opportunity_name": opportunity.external_id,
        "revenue": float(revenue),
        "win_probability": float(win_probability),
    }


async def build_admin_dashboard(session: AsyncSession) -> dict:
    territories = list((await session.execute(select(Territory))).scalars())
    nodes = list((await session.execute(select(Node))).scalars())
    opportunities = list((await session.execute(select(Opportunity))).scalars())
    users = list(
        (await session.execute(select(User).where(User.role == UserRole.REP))).scalars()
    )

    territory_payload = []
    reps_payload = []
    opps_by_node: dict[uuid.UUID, list[Opportunity]] = {}
    opps_with_revenue: dict[uuid.UUID, int] = {}

    for opportunity in opportunities:
        if opportunity.revenue is not None:
            opps_with_revenue[opportunity.territory_id] = (
                opps_with_revenue.get(opportunity.territory_id, 0) + 1
            )
        if opportunity.assigned_node_id is not None:
            opps_by_node.setdefault(opportunity.assigned_node_id, []).append(opportunity)

    nodes_by_territory: dict[uuid.UUID, list[Node]] = {}
    for node in nodes:
        nodes_by_territory.setdefault(node.territory_id, []).append(node)

    for territory in territories:
        territory_nodes = nodes_by_territory.get(territory.id, [])
        active_nodes = [node for node in territory_nodes if node.is_active]
        commissions = [_commission_value(node) for node in active_nodes]
        avg, variance, std_dev, spread_pct = _stats(commissions)
        territory_payload.append(
            {
                "territory_id": str(territory.id),
                "territory_code": _territory_code(territory.name),
                "territory_name": territory.name,
                "reps": len(active_nodes),
                "opps_with_revenue": opps_with_revenue.get(territory.id, 0),
                "avg_commission": float(avg),
                "variance_commission": float(variance),
                "std_dev_commission": float(std_dev),
                "spread_pct": float(spread_pct),
            }
        )

    for node in nodes:
        node_commission = _commission_value(node)
        username = next((user.username for user in users if user.rep_id == node.id), None)
        territory_name = next(
            (territory.name for territory in territories if territory.id == node.territory_id),
            "UNKNOWN",
        )
        reps_payload.append(
            {
                "id": str(node.id),
                "name": node.name,
                "username": username or node.name,
                "territory_id": str(node.territory_id),
                "territory_code": _territory_code(territory_name),
                "is_active": node.is_active,
                "actual_commission": float(node_commission),
                "opportunities": [
                    _opportunity_view(opportunity)
                    for opportunity in sorted(
                        opps_by_node.get(node.id, []),
                        key=lambda item: (item.commission or Decimal("0")),
                        reverse=True,
                    )
                ],
            }
        )

    return {"territories": territory_payload, "reps": reps_payload}


async def build_rep_dashboard(session: AsyncSession, rep_id: uuid.UUID) -> dict | None:
    node = await session.get(Node, rep_id)
    if node is None:
        return None
    territory = await session.get(Territory, node.territory_id)
    territory_name = territory.name if territory else "UNKNOWN"

    territory_nodes = list(
        (
            await session.execute(
                select(Node).where(
                    Node.territory_id == node.territory_id,
                    Node.is_active.is_(True),
                )
            )
        ).scalars()
    )
    commissions = [_commission_value(item) for item in territory_nodes]
    avg, variance, std_dev, spread_pct = _stats(commissions)

    opportunities = list(
        (
            await session.execute(
                select(Opportunity).where(Opportunity.assigned_node_id == node.id)
            )
        ).scalars()
    )

    return {
        "rep_id": str(node.id),
        "rep_name": node.name,
        "territory_id": str(node.territory_id),
        "territory_code": _territory_code(territory_name),
        "actual_commission": float(_commission_value(node)),
        "territory_avg_commission": float(avg),
        "territory_variance_commission": float(variance),
        "territory_std_dev_commission": float(std_dev),
        "territory_spread_pct": float(spread_pct),
        "opportunities": [
            _opportunity_view(opportunity)
            for opportunity in sorted(
                opportunities,
                key=lambda item: (item.commission or Decimal("0")),
                reverse=True,
            )
        ],
    }
