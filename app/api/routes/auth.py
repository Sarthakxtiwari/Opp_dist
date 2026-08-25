import re
import uuid

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.api.deps import AdminUserDep, CurrentUserDep, RegistryDep, SessionDep
from app.models.node import Node
from app.models.territory import Territory
from app.models.user import User, UserRole
from app.repositories import user_repo
from app.schemas.auth import (
    DeleteUserResponse,
    LoginRequest,
    LoginResponse,
    RegisterRequest,
    RegisterResponse,
    UserRead,
)
from app.services import auth_service, node_service

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _sanitize_username(value: str) -> str:
    lowered = value.strip().lower()
    candidate = re.sub(r"[^a-z0-9\-]+", "-", lowered).strip("-")
    return candidate


@router.post("/login", response_model=LoginResponse)
async def login(payload: LoginRequest, session: SessionDep):
    await auth_service.ensure_admin_user(session)
    user = await auth_service.authenticate(
        session,
        username=payload.username,
        password=payload.password,
    )
    if user is None:
        raise HTTPException(status_code=401, detail="invalid username or password")
    token = auth_service.create_access_token(user)
    return LoginResponse(access_token=token, user=UserRead.model_validate(user))


@router.get("/me", response_model=UserRead)
async def me(user: CurrentUserDep):
    return UserRead.model_validate(user)


@router.post("/register", response_model=RegisterResponse)
async def register_user(
    payload: RegisterRequest,
    session: SessionDep,
    registry: RegistryDep,
    _admin: AdminUserDep,
):
    rep_name = payload.rep_name.strip()
    if not rep_name:
        raise HTTPException(status_code=400, detail="rep_name is required")
    username = payload.username.strip() if payload.username else ""
    candidate = _sanitize_username(username) if username else auth_service.default_rep_username(rep_name)
    if not candidate:
        raise HTTPException(status_code=400, detail="username is invalid")

    existing_user = await user_repo.get_by_username(session, candidate)
    if existing_user is not None:
        raise HTTPException(status_code=409, detail="username already exists")
    territory = await session.get(Territory, payload.territory_id)
    if territory is None:
        raise HTTPException(status_code=404, detail="territory not found")

    existing_rep = (
        await session.execute(
            select(Node).where(Node.name == rep_name, Node.territory_id == payload.territory_id)
        )
    ).scalar_one_or_none()
    if existing_rep is not None:
        raise HTTPException(
            status_code=409,
            detail="sales rep already exists in this territory",
        )

    rep_node = await node_service.create_node(
        session,
        registry,
        name=rep_name,
        territory_id=payload.territory_id,
    )
    generated_password = rep_name
    user = User(
        username=candidate,
        password_hash=auth_service.hash_password(generated_password),
        role=UserRole.REP,
        rep_id=rep_node.id,
    )
    session.add(user)
    await session.commit()

    return RegisterResponse(
        id=user.id,
        username=user.username,
        role=user.role.value,
        rep_id=rep_node.id,
        rep_name=rep_node.name,
        territory_id=rep_node.territory_id,
        generated_password=generated_password,
    )


@router.delete("/users/{rep_id}", response_model=DeleteUserResponse)
async def delete_user(
    rep_id: uuid.UUID,
    session: SessionDep,
    registry: RegistryDep,
    _admin: AdminUserDep,
):
    rep_user = await user_repo.get_by_rep_id(session, rep_id)
    if rep_user is None:
        raise HTTPException(status_code=404, detail="user not found for rep")
    if rep_user.role != UserRole.REP:
        raise HTTPException(status_code=409, detail="admin users cannot be deleted here")

    node = await session.get(Node, rep_id)
    reassigned: list[uuid.UUID] = []
    if node is not None and node.is_active:
        reassigned = await node_service.delete_node(session, registry, node)
    await session.delete(rep_user)
    await session.commit()
    return DeleteUserResponse(
        status="deleted",
        rep_id=rep_id,
        username=rep_user.username,
        reassigned_opportunity_ids=reassigned,
    )
