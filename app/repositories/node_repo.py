import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.node import Node


async def get(session: AsyncSession, node_id: uuid.UUID) -> Node | None:
    return await session.get(Node, node_id)


async def get_for_update(session: AsyncSession, node_id: uuid.UUID) -> Node | None:
    """Row-locked read; serializes concurrent commission updates on the same node."""
    stmt = select(Node).where(Node.id == node_id).with_for_update()
    return (await session.execute(stmt)).scalar_one_or_none()


async def list_active_in_territory(
    session: AsyncSession, territory_id: uuid.UUID
) -> list[Node]:
    stmt = select(Node).where(
        Node.territory_id == territory_id, Node.is_active.is_(True)
    )
    return list((await session.execute(stmt)).scalars())
