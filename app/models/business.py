"""Stores (tenants). Every other table belongs to exactly one store through business_id."""
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, Numeric, String, func, text
from sqlalchemy.orm import Mapped, declared_attr, mapped_column

from app.models.base import Base

# Store codes avoid look-alike characters (0/O, 1/I/L) so they can be read out over the phone.
STORE_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
STORE_CODE_LENGTH = 6


class Business(Base):
    __tablename__ = "businesses"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(12), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    business_type: Mapped[str] = mapped_column(String(40))
    country: Mapped[str] = mapped_column(String(2))
    city: Mapped[str | None] = mapped_column(String(80), nullable=True)
    currency: Mapped[str] = mapped_column(String(3))
    timezone: Mapped[str] = mapped_column(String(64))
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    address: Mapped[str | None] = mapped_column(String(200), nullable=True)
    # Printed at the bottom of every receipt.
    receipt_footer: Mapped[str | None] = mapped_column(String(300), nullable=True)
    # True: shelf prices already include tax (common in small shops). False: tax is added at the till.
    prices_include_tax: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # Tax rate filled in for new products, in percent.
    default_tax_rate: Mapped[float] = mapped_column(Numeric(5, 2, asdecimal=False), default=0, server_default=text("0"))
    # Days a supplier usually takes to deliver; used for reorder points.
    lead_time_days: Mapped[int] = mapped_column(Integer, default=7, server_default=text("7"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TenantMixin:
    """Adds business_id. Queries on these tables are filtered to the current store
    automatically (app/tenancy.py) and by row-level security in PostgreSQL."""

    @declared_attr
    def business_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("businesses.id"), index=True)
