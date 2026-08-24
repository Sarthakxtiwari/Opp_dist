import uuid
from decimal import Decimal

import sqlalchemy as sa
from sqlalchemy import Enum, ForeignKey, Numeric
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base
from app.models.base import TimestampMixin, UUIDPKMixin
from app.models.enums import OpportunityStatus, PredictedClass


class Opportunity(UUIDPKMixin, TimestampMixin, Base):
    __tablename__ = "opportunities"

    external_id: Mapped[str] = mapped_column(unique=True, index=True)
    territory_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid, ForeignKey("territories.id"), index=True
    )
    predicted_class: Mapped[PredictedClass] = mapped_column(
        Enum(PredictedClass, name="predicted_class_enum"), nullable=False
    )
    revenue: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    commission_rate: Mapped[Decimal | None] = mapped_column(Numeric(9, 6), nullable=True)
    commission: Mapped[Decimal | None] = mapped_column(Numeric(18, 2), nullable=True)
    status: Mapped[OpportunityStatus] = mapped_column(
        Enum(OpportunityStatus, name="opportunity_status_enum"),
        nullable=False,
        default=OpportunityStatus.POOLED,
    )
    assigned_node_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid, ForeignKey("nodes.id"), nullable=True, index=True
    )
