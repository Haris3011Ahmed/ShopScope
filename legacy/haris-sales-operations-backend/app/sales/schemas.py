from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class SaleItemIn(BaseModel):
    product_id: int
    quantity: int = Field(gt=0)


class SaleCreate(BaseModel):
    items: list[SaleItemIn] = Field(min_length=1)
    payment_method: str = Field(min_length=1, max_length=30)
    customer_name: str | None = Field(default=None, max_length=200)


class ReceiptItem(BaseModel):
    product_name: str
    quantity: int
    unit_price: float
    subtotal: float


class SaleReceipt(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    cashier_name: str
    items: list[ReceiptItem]
    total_amount: float
    payment_method: str
    customer_name: str | None
    created_at: datetime
