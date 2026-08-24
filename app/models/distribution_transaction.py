import uuid
from datetime import datetime
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import UUIDPKMixin
from app.models.enums import PredictedClass, TransactionReason


class DistributionTransaction(UUIDPKMixin, Base):
    __tablename__ = "distribution_transactions"

    opportunity_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("opportunities.id"), index=True
    )
    node_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("nodes.id"), index=True
    )
    territory_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("territories.id"), index=True
    )
    track: Mapped[PredictedClass] = mapped_column(
        Enum(PredictedClass, name="predicted_class_enum"), nullable=False
    )
    commission_delta: Mapped[Decimal] = mapped_column(Numeric(18, 2), nullable=False)
    reason: Mapped[TransactionReason] = mapped_column(
        Enum(TransactionReason, name="transaction_reason_enum"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
