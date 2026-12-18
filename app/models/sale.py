from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.business import TenantMixin
from app.models.base import MONEY, UNIT_COST, Base
from app.models.product import Product
from app.models.user import User


class Sale(TenantMixin, Base):
    __tablename__ = "sales"

    id: Mapped[int] = mapped_column(primary_key=True)
    cashier_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    total_amount: Mapped[float] = mapped_column(MONEY)
    payment_method: Mapped[str] = mapped_column(String(30))
    customer_name: Mapped[str | None] = mapped_column(String(200), nullable=True)
    customer_id: Mapped[int | None] = mapped_column(ForeignKey("customers.id"), nullable=True, index=True)
    shift_id: Mapped[int | None] = mapped_column(ForeignKey("shifts.id"), nullable=True, index=True)
    # Worked out by the C++ engine's cart module at checkout:
    # subtotal (before discounts) - discount_amount (+ tax when prices exclude it) = total_amount.
    subtotal: Mapped[float] = mapped_column(MONEY, default=0.0, server_default=text("0"))
    discount_amount: Mapped[float] = mapped_column(MONEY, default=0.0, server_default=text("0"))
    tax_amount: Mapped[float] = mapped_column(MONEY, default=0.0, server_default=text("0"))
    amount_tendered: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    change_due: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)

    cashier: Mapped[User] = relationship(lazy="joined")
    items: Mapped[list["SaleItem"]] = relationship(back_populates="sale", lazy="selectin")


class SaleItem(TenantMixin, Base):
    __tablename__ = "sale_items"
    __table_args__ = (CheckConstraint("quantity > 0", name="ck_sale_items_qty_positive"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    sale_id: Mapped[int] = mapped_column(ForeignKey("sales.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    # Snapshot of the price AT THE TIME OF SALE, never a live lookup.
    unit_price: Mapped[float] = mapped_column(MONEY)
    # Snapshot of the product's cost_price (weighted average) AT THE TIME OF SALE.
    # Needed later to calculate profit correctly.
    unit_cost: Mapped[float] = mapped_column(UNIT_COST, default=0.0, server_default=text("0"))
    # What the customer paid for this line, after discounts (tax included).
    subtotal: Mapped[float] = mapped_column(MONEY)
    discount_amount: Mapped[float] = mapped_column(MONEY, default=0.0, server_default=text("0"))
    tax_amount: Mapped[float] = mapped_column(MONEY, default=0.0, server_default=text("0"))

    sale: Mapped[Sale] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")
