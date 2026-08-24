import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.enums import OpportunityStatus, PredictedClass


class OpportunityIngest(BaseModel):
    """Internal ingestion shape. Salesforce column mapping happens in adapters/, never here."""

    external_id: str
    territory_id: uuid.UUID
    predicted_class: PredictedClass
    revenue: Decimal | None = Field(default=None, ge=0)
    commission_rate: Decimal | None = Field(default=None, ge=0, le=1)

    @model_validator(mode="after")
    def revenue_requires_rate(self) -> "OpportunityIngest":
        if self.revenue is not None and self.commission_rate is None:
            raise ValueError("commission_rate is required when revenue is provided")
        return self


class RevenueUpdate(BaseModel):
    revenue: Decimal = Field(ge=0)
    commission_rate: Decimal = Field(ge=0, le=1)


class PredictedClassUpdate(BaseModel):
    predicted_class: PredictedClass


class OpportunityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    external_id: str
    territory_id: uuid.UUID
    predicted_class: PredictedClass
    revenue: Decimal | None
    commission_rate: Decimal | None
    commission: Decimal | None
    status: OpportunityStatus
    assigned_node_id: uuid.UUID | None
