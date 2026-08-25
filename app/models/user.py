import enum
import uuid

import sqlalchemy as sa
from sqlalchemy import Enum, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin


class UserRole(str, enum.Enum):
    ADMIN = "admin"
    REP = "rep"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(sa.String(128), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(sa.String(256), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        Enum(UserRole, name="user_role_enum"), nullable=False
    )
    rep_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("nodes.id"), nullable=True, index=True
    )
