"""Purchase orders: stock ordered from a supplier, received in one or more deliveries."""
from datetime import date, datetime

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Integer, String, Text, func, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import UNIT_COST, Base
from app.models.business import TenantMixin
from app.models.partner import Supplier
from app.models.product import Product

PO_DRAFT, PO_ORDERED, PO_PARTIAL, PO_RECEIVED, PO_CANCELLED = "draft", "ordered", "partial", "received", "cancelled"
PO_STATUSES = (PO_DRAFT, PO_ORDERED, PO_PARTIAL, PO_RECEIVED, PO_CANCELLED)


class PurchaseOrder(TenantMixin, Base):
    __tablename__ = "purchase_orders"
    __table_args__ = (
        CheckConstraint("status IN ('draft', 'ordered', 'partial', 'received', 'cancelled')",
                        name="ck_purchase_orders_status"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    supplier_id: Mapped[int | None] = mapped_column(ForeignKey("suppliers.id"), nullable=True, index=True)
    status: Mapped[str] = mapped_column(String(20), default=PO_DRAFT, server_default=text("'draft'"))
    expected_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ordered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    supplier: Mapped[Supplier | None] = relationship(lazy="joined")
    items: Mapped[list["PurchaseOrderItem"]] = relationship(back_populates="order", lazy="selectin",
                                                            order_by="PurchaseOrderItem.id")

    @property
    def total_cost(self) -> float:
        return round(sum(item.quantity_ordered * float(item.unit_cost) for item in self.items), 2)

    @property
    def units_ordered(self) -> int:
        return sum(item.quantity_ordered for item in self.items)

    @property
    def units_received(self) -> int:
        return sum(item.quantity_received for item in self.items)


class PurchaseOrderItem(TenantMixin, Base):
    __tablename__ = "purchase_order_items"
    __table_args__ = (
        CheckConstraint("quantity_ordered > 0", name="ck_po_items_qty_positive"),
        CheckConstraint("quantity_received >= 0", name="ck_po_items_received_nonneg"),
        CheckConstraint("unit_cost >= 0", name="ck_po_items_cost_nonneg"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("purchase_orders.id"), index=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    quantity_ordered: Mapped[int] = mapped_column(Integer)
    quantity_received: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    unit_cost: Mapped[float] = mapped_column(UNIT_COST)

    order: Mapped[PurchaseOrder] = relationship(back_populates="items")
    product: Mapped[Product] = relationship(lazy="joined")

    @property
    def outstanding(self) -> int:
        return max(0, self.quantity_ordered - self.quantity_received)
