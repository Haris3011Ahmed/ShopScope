"""Stores (tenants). Every other table belongs to exactly one store through business_id."""
from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, String, func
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
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TenantMixin:
    """Adds business_id. Queries on these tables are filtered to the current store
    automatically (app/tenancy.py) and by row-level security in PostgreSQL."""

    @declared_attr
    def business_id(cls) -> Mapped[int]:
        return mapped_column(ForeignKey("businesses.id"), index=True)
