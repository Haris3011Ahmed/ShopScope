"""Shapes of the data going in and out of /api/products and /api/categories."""

from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Money = Annotated[float, Field(ge=0, le=100_000_000, allow_inf_nan=False)]
Count = Annotated[int, Field(ge=0, le=1_000_000)]


class ProductCreate(BaseModel):
    name: str = Field(min_length=1, max_length=200)
    category_id: int
    cost_price: Money = 0.0
    sell_price: Money
    stock_quantity: Count = 0
    min_threshold: Count = 0


class ProductUpdate(BaseModel):
    """Any subset of the create fields.

    `stock_quantity` is accepted here ONLY so the route can answer it with a clear
    400 error. Stock changes through purchases, sales, returns and adjustments.
    """

    name: str | None = Field(default=None, min_length=1, max_length=200)
    category_id: int | None = None
    cost_price: Money | None = None
    sell_price: Money | None = None
    min_threshold: Count | None = None
    stock_quantity: int | None = None


class ProductOut(BaseModel):
    """Full view: owner and stock keeper."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category_id: int
    image_path: str | None
    cost_price: float
    sell_price: float
    stock_quantity: int
    min_threshold: int
    is_active: bool


class ProductSaleView(BaseModel):
    """Cashier view. It deliberately has NO cost_price and NO min_threshold."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    sell_price: float
    stock_quantity: int
    image_path: str | None


class CategoryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
