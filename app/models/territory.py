from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, UUIDPKMixin


class Territory(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "territories"

    name: Mapped[str] = mapped_column(unique=True, index=True)
