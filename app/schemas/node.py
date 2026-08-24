import uuid
from decimal import Decimal

from pydantic import BaseModel, ConfigDict


class NodeCreate(BaseModel):
    name: str
    territory_id: uuid.UUID


class NodeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    territory_id: uuid.UUID
    gained_commission_won: Decimal
    gained_commission_lost: Decimal
    is_active: bool


class NodeDeleteResult(BaseModel):
    node_id: uuid.UUID
    reassigned_opportunity_ids: list[uuid.UUID]
