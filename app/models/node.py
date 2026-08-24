import uuid
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import ForeignKey, Numeric, Boolean
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, UUIDPKMixin


class Node(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "nodes"

    name: Mapped[str]
    territory_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("territories.id"), index=True
    )
    gained_commission_won: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    gained_commission_lost: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    # Median seed at join time (§4.4). Has no ledger row, so the consistency
    # check must subtract it before comparing balances to ledger sums.
    seed_commission_won: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
    seed_commission_lost: Mapped[Decimal] = mapped_column(
        Numeric(18, 2), nullable=False, default=Decimal("0")
    )
