from __future__ import annotations

import hashlib
import hmac
import os
import re
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.user import User, UserRole
from app.repositories import user_repo

DEFAULT_ADMIN_USERNAME = "admin"
DEFAULT_ADMIN_PASSWORD = "admin"


def _slugify_username(value: str) -> str:
    normalized = re.sub(r"[^a-zA-Z0-9]+", "-", value.strip().lower())
    return normalized.strip("-")


def normalize_username(value: str) -> str:
    result = value.strip()
    if not result:
        raise ValueError("username cannot be empty")
    return result


def default_rep_username(rep_name: str) -> str:
    base = _slugify_username(rep_name)
    return base or "rep-user"


def hash_password(password: str) -> str:
    if not password:
        raise ValueError("password cannot be empty")
    salt = os.urandom(16)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
    return f"{salt.hex()}:{digest.hex()}"


def verify_password(password: str, password_hash: str) -> bool:
    try:
        salt_hex, digest_hex = password_hash.split(":")
    except ValueError:
        return False
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(digest_hex)
    actual = hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 120_000)
    return hmac.compare_digest(actual, expected)


def create_access_token(user: User) -> str:
    now = datetime.now(UTC)
    payload = {
        "sub": str(user.id),
        "username": user.username,
        "role": user.role.value,
        "rep_id": str(user.rep_id) if user.rep_id else None,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.jwt_exp_minutes)).timestamp()),
    }
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict:
    return jwt.decode(
        token,
        settings.jwt_secret,
        algorithms=[settings.jwt_algorithm],
    )


async def authenticate(
    session: AsyncSession, *, username: str, password: str
) -> User | None:
    user = await user_repo.get_by_username(session, normalize_username(username))
    if user is None:
        return None
    return user if verify_password(password, user.password_hash) else None


async def ensure_admin_user(session: AsyncSession) -> None:
    existing = await user_repo.get_by_username(session, DEFAULT_ADMIN_USERNAME)
    if existing is not None:
        return
    user = User(
        username=DEFAULT_ADMIN_USERNAME,
        password_hash=hash_password(DEFAULT_ADMIN_PASSWORD),
        role=UserRole.ADMIN,
        rep_id=None,
    )
    session.add(user)
    await session.commit()


def parse_rep_id(value: str) -> uuid.UUID:
    return uuid.UUID(value)
