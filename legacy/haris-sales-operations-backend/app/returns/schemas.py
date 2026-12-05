from datetime import datetime

from pydantic import BaseModel, Field


class ReturnItemIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class ReturnCreate(BaseModel):
    sale_id: int
    items: list[ReturnItemIn] = Field(min_length=1)
    reason: str | None = Field(default=None, max_length=500)


class ReturnItemOut(BaseModel):
    product_id: int
    quantity: int


class ReturnOut(BaseModel):
    id: int
    sale_id: int
    items: list[ReturnItemOut]
    reason: str | None
    created_at: datetime
