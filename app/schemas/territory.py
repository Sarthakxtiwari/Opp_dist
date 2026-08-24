import uuid

from pydantic import BaseModel, ConfigDict


class TerritoryCreate(BaseModel):
    name: str


class TerritoryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
