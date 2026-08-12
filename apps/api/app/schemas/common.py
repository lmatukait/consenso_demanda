from uuid import UUID

from pydantic import BaseModel, ConfigDict


class MessageResponse(BaseModel):
    message: str


class CountResponse(BaseModel):
    total: int


class IdResponse(BaseModel):
    id: UUID


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)
