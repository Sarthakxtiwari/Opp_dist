import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.deps import SessionDep
from app.models.territory import Territory
from app.schemas.territory import TerritoryCreate, TerritoryRead

router = APIRouter(prefix="/territories", tags=["territories"])


@router.post("", response_model=TerritoryRead, status_code=201)
async def create_territory(payload: TerritoryCreate, session: SessionDep):
    territory = Territory(name=payload.name)
    session.add(territory)
    await session.commit()
    return territory


@router.get("", response_model=list[TerritoryRead])
async def list_territories(session: SessionDep):
    return list((await session.execute(select(Territory))).scalars())


@router.get("/{territory_id}", response_model=TerritoryRead)
async def read_territory(territory_id: uuid.UUID, session: SessionDep):
    territory = await session.get(Territory, territory_id)
    if territory is None:
        raise HTTPException(status_code=404, detail="territory not found")
    return territory
