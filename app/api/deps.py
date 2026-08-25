from typing import Annotated

import uuid

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.heap.territory_heap_registry import TerritoryHeapRegistry, registry
from app.models.user import User, UserRole
from app.repositories import node_repo, user_repo
from app.services import auth_service


def get_registry() -> TerritoryHeapRegistry:
    return registry


SessionDep = Annotated[AsyncSession, Depends(get_session)]
RegistryDep = Annotated[TerritoryHeapRegistry, Depends(get_registry)]

bearer_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    session: SessionDep,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None, Depends(bearer_scheme)
    ],
) -> User:
    if credentials is None:
        raise HTTPException(status_code=401, detail="missing bearer token")
    try:
        payload = auth_service.decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (
        jwt.ExpiredSignatureError,
        jwt.InvalidTokenError,
        KeyError,
        ValueError,
    ) as exc:
        raise HTTPException(status_code=401, detail="invalid or expired token") from exc
    user = await user_repo.get_by_id(session, user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="user not found")
    return user


CurrentUserDep = Annotated[User, Depends(get_current_user)]


async def get_admin_user(user: CurrentUserDep) -> User:
    if user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="admin access required")
    return user


AdminUserDep = Annotated[User, Depends(get_admin_user)]


async def get_rep_node_for_user(session: SessionDep, user: CurrentUserDep):
    if user.rep_id is None:
        raise HTTPException(status_code=403, detail="rep account is not linked")
    rep = await node_repo.get(session, uuid.UUID(str(user.rep_id)))
    if rep is None:
        raise HTTPException(status_code=404, detail="rep not found")
    return rep
