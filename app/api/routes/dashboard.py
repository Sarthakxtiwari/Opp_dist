import uuid

from fastapi import APIRouter, HTTPException

from app.api.deps import AdminUserDep, CurrentUserDep, SessionDep
from app.models.user import UserRole
from app.schemas.dashboard import AdminDashboardResponse, RepDashboardResponse
from app.services import dashboard_service

router = APIRouter(prefix="/api", tags=["dashboard"])


@router.get("/dashboard", response_model=AdminDashboardResponse)
async def dashboard(session: SessionDep, _admin: AdminUserDep):
    data = await dashboard_service.build_admin_dashboard(session)
    return AdminDashboardResponse.model_validate(data)


@router.get("/reps/{rep_id}/dashboard", response_model=RepDashboardResponse)
async def rep_dashboard(rep_id: uuid.UUID, session: SessionDep, user: CurrentUserDep):
    if user.role == UserRole.REP and user.rep_id != rep_id:
        raise HTTPException(status_code=403, detail="reps can only view their own dashboard")
    payload = await dashboard_service.build_rep_dashboard(session, rep_id)
    if payload is None:
        raise HTTPException(status_code=404, detail="rep not found")
    return RepDashboardResponse.model_validate(payload)
