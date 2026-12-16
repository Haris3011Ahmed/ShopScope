from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Integer, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.business import TenantMixin
from app.models.base import MONEY, UNIT_COST, Base


class ProductMetric(TenantMixin, Base):
    """Results of the C++ engine's costing run, one row per product.

    Written only by app.services.stock_age_service; pages read it and never wait for the engine.
    """
    __tablename__ = "product_metrics"

    product_id: Mapped[int] = mapped_column(ForeignKey("products.id"), primary_key=True)
    opening_qty: Mapped[int] = mapped_column(Integer)
    avg_cost: Mapped[float] = mapped_column(UNIT_COST)
    fifo_value: Mapped[float] = mapped_column(MONEY)
    fifo_unit_cost: Mapped[float] = mapped_column(UNIT_COST)
    fifo_cogs: Mapped[float] = mapped_column(MONEY)
    avg_age_days: Mapped[float] = mapped_column(Numeric(8, 1, asdecimal=False))
    oldest_age_days: Mapped[int] = mapped_column(Integer)
    qty_0_30: Mapped[int] = mapped_column(Integer)
    qty_31_60: Mapped[int] = mapped_column(Integer)
    qty_61_90: Mapped[int] = mapped_column(Integer)
    qty_90_plus: Mapped[int] = mapped_column(Integer)
    flag: Mapped[str] = mapped_column(String(30))
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
