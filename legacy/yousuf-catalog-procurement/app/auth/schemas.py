"""Shapes of the data going in and out of the auth routes (checked by Pydantic)."""

from pydantic import BaseModel, ConfigDict


class LoginRequest(BaseModel):
    username: str
    password: str


class UserBrief(BaseModel):
    """What the frontend is allowed to know about the logged-in user."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserBrief


class MessageOut(BaseModel):
    detail: str
