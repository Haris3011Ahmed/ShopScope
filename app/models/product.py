from datetime import datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    Integer,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.business import TenantMixin
from app.models.base import MONEY, UNIT_COST, Base


class Category(TenantMixin, Base):
    __tablename__ = "categories"
    __table_args__ = (UniqueConstraint("business_id", "name", name="uq_categories_business_name"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))


class Product(TenantMixin, Base):
    __tablename__ = "products"
    __table_args__ = (
        # Safety nets inside the database itself, in case any code has a bug.
        CheckConstraint("stock_quantity >= 0", name="ck_products_stock_nonneg"),
        CheckConstraint("cost_price >= 0", name="ck_products_cost_nonneg"),
        CheckConstraint("sell_price >= 0", name="ck_products_sell_nonneg"),
        CheckConstraint("min_threshold >= 0", name="ck_products_threshold_nonneg"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    image_path: Mapped[str | None] = mapped_column(String(500), nullable=True)
    # cost_price IS the weighted-average cost, updated by the costing engine.
    cost_price: Mapped[float] = mapped_column(UNIT_COST, default=0.0, server_default=text("0"))
    sell_price: Mapped[float] = mapped_column(MONEY)
    stock_quantity: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    min_threshold: Mapped[int] = mapped_column(Integer, default=0, server_default=text("0"))
    # Soft delete: products are never removed, only switched off.
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    category: Mapped[Category] = relationship(lazy="joined")
