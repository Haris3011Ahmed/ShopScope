"""Stock changes that are not sales, purchases or returns: counts, damage, loss, corrections."""
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, func
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import UNIT_COST, Base
from app.models.business import TenantMixin

ADJUSTMENT_REASONS = {
    "count": "Stock count",
    "damaged": "Damaged",
    "expired": "Expired",
    "lost": "Lost or stolen",
    "found": "Found",
    "correction": "Correction",
    "opening": "Opening stock",
}


class StockAdjustment(TenantMixin, Base):
    __tablename__ = "stock_adjustments"
    __table_args__ = (CheckConstraint("quantity <> 0", name="ck_stock_adjustments_qty_nonzero"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), index=True)
    # Signed: +5 adds five units, -2 removes two.
    quantity: Mapped[int] = mapped_column(Integer)
    stock_after: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(String(20))
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # Average cost at the time, so the value of losses can be reported later.
    unit_cost: Mapped[float] = mapped_column(UNIT_COST)
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), index=True)
