import uuid

from pydantic import BaseModel, ConfigDict


class LoginRequest(BaseModel):
    username: str
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: str
    rep_id: uuid.UUID | None


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserRead


class RegisterRequest(BaseModel):
    username: str | None = None
    rep_name: str
    territory_id: uuid.UUID


class RegisterResponse(BaseModel):
    id: int
    username: str
    role: str
    rep_id: uuid.UUID
    rep_name: str
    territory_id: uuid.UUID
    generated_password: str


class DeleteUserResponse(BaseModel):
    status: str
    rep_id: uuid.UUID
    username: str
    reassigned_opportunity_ids: list[uuid.UUID]
