import uuid
from decimal import Decimal

import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.core.db import Base
from app.heap.territory_heap_registry import TerritoryHeapRegistry
from app.models.enums import PredictedClass
from app.models.opportunity import Opportunity
from app.models.territory import Territory
from app.services import node_service

# Integration tests run on in-memory SQLite for portability; production targets
# Postgres. The models are dialect-agnostic, and SQLite ignores FOR UPDATE
# (harmless here — these tests are single-threaded).
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def session():
    engine = create_async_engine(TEST_DB_URL)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    async with factory() as s:
        yield s
    await engine.dispose()


@pytest.fixture
def registry():
    return TerritoryHeapRegistry()


@pytest_asyncio.fixture
async def territory(session):
    t = Territory(name=f"territory-{uuid.uuid4().hex[:8]}")
    session.add(t)
    await session.commit()
    return t


@pytest_asyncio.fixture
async def make_node(session, registry, territory):
    async def _make(name: str, territory_id=None):
        return await node_service.create_node(
            session, registry, name=name, territory_id=territory_id or territory.id
        )

    return _make


@pytest_asyncio.fixture
async def make_opportunity(session, territory):
    async def _make(
        external_id: str,
        predicted_class: PredictedClass = PredictedClass.WON,
        territory_id=None,
    ):
        opp = Opportunity(
            external_id=external_id,
            territory_id=territory_id or territory.id,
            predicted_class=predicted_class,
        )
        session.add(opp)
        await session.commit()
        return opp

    return _make


def D(x) -> Decimal:
    return Decimal(str(x))
