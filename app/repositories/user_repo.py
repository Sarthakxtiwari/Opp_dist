import uuid

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User


async def get_by_username(session: AsyncSession, username: str) -> User | None:
    stmt = select(User).where(User.username == username)
    return (await session.execute(stmt)).scalar_one_or_none()


async def get_by_id(session: AsyncSession, user_id: int) -> User | None:
    return await session.get(User, user_id)


async def get_by_rep_id(session: AsyncSession, rep_id: uuid.UUID) -> User | None:
    stmt = select(User).where(User.rep_id == rep_id)
    return (await session.execute(stmt)).scalar_one_or_none()
