import uuid

from fastapi import APIRouter, HTTPException

from app.api.deps import RegistryDep, SessionDep
from app.repositories import opportunity_repo
from app.schemas.opportunity import (
    OpportunityIngest,
    OpportunityRead,
    PredictedClassUpdate,
    RevenueUpdate,
)
from app.services import distribution_service, opportunity_service
from app.services.distribution_service import NoActiveNodesError

router = APIRouter(prefix="/opportunities", tags=["opportunities"])


async def _load(session: SessionDep, opportunity_id: uuid.UUID):
    opportunity = await opportunity_repo.get(session, opportunity_id)
    if opportunity is None:
        raise HTTPException(status_code=404, detail="opportunity not found")
    return opportunity


@router.post("", response_model=OpportunityRead)
async def ingest_opportunity(
    payload: OpportunityIngest, session: SessionDep, registry: RegistryDep
):
    try:
        return await opportunity_service.ingest(session, registry, payload)
    except NoActiveNodesError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/{opportunity_id}", response_model=OpportunityRead)
async def read_opportunity(opportunity_id: uuid.UUID, session: SessionDep):
    return await _load(session, opportunity_id)


@router.patch("/{opportunity_id}/revenue", response_model=OpportunityRead)
async def update_revenue(
    opportunity_id: uuid.UUID,
    payload: RevenueUpdate,
    session: SessionDep,
    registry: RegistryDep,
):
    opportunity = await _load(session, opportunity_id)
    try:
        return await distribution_service.set_revenue(
            session, registry, opportunity, payload.revenue, payload.commission_rate
        )
    except NoActiveNodesError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.patch("/{opportunity_id}/predicted-class", response_model=OpportunityRead)
async def update_predicted_class(
    opportunity_id: uuid.UUID,
    payload: PredictedClassUpdate,
    session: SessionDep,
    registry: RegistryDep,
):
    opportunity = await _load(session, opportunity_id)
    return await distribution_service.flip_predicted_class(
        session, registry, opportunity, payload.predicted_class
    )
