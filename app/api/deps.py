from typing import Annotated

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.heap.territory_heap_registry import TerritoryHeapRegistry, registry


def get_registry() -> TerritoryHeapRegistry:
    return registry


SessionDep = Annotated[AsyncSession, Depends(get_session)]
RegistryDep = Annotated[TerritoryHeapRegistry, Depends(get_registry)]
