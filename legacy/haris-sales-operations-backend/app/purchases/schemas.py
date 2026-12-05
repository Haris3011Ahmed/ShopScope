"""Shapes of the data going in and out of /api/purchases."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.inventory.schemas import Money, ProductOut


class PurchaseCreate(BaseModel):
    product_id: int
    # Plain int on purpose: a zero or negative quantity is answered with a clear 400
    # by the route (the spec asks for 400, not the automatic 422).
    quantity: int
    unit_cost: Money
    supplier: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=2000)


class PurchaseOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    product_id: int
    quantity: int
    unit_cost: float
    supplier: str | None
    note: str | None
    created_by: int
    created_at: datetime


class PurchaseResult(BaseModel):
    purchase: PurchaseOut
    product: ProductOut
