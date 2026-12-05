"""Shapes of the data going in and out of the /api/users routes."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Role = Literal["owner", "cashier", "stock_keeper"]


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^\S+$")  # no spaces
    password: str = Field(min_length=8, max_length=72)
    full_name: str = Field(min_length=1, max_length=100)
    role: Role


class UserUpdate(BaseModel):
    """Any subset of these fields. Anything else sent (username, password...) is ignored."""

    full_name: str | None = Field(default=None, min_length=1, max_length=100)
    role: Role | None = None
    is_active: bool | None = None


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    full_name: str
    role: str
    is_active: bool
