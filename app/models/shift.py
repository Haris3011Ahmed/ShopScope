"""Till shifts: a cash drawer opened with a float and closed with a count (X and Z reports)."""
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import MONEY, Base
from app.models.business import TenantMixin
from app.models.user import User


class Shift(TenantMixin, Base):
    __tablename__ = "shifts"
    __table_args__ = (CheckConstraint("opening_float >= 0", name="ck_shifts_float_nonneg"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    opened_by: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    opening_float: Mapped[float] = mapped_column(MONEY)
    closed_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    counted_cash: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    expected_cash: Mapped[float | None] = mapped_column(MONEY, nullable=True)
    note: Mapped[str | None] = mapped_column(String(300), nullable=True)

    opener: Mapped[User] = relationship(foreign_keys=[opened_by], lazy="joined")

    @property
    def is_open(self) -> bool:
        return self.closed_at is None


class CashMovement(TenantMixin, Base):
    """Money put into or taken out of the drawer that is not a sale or refund (change float top-up, paying a delivery)."""
    __tablename__ = "cash_movements"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_cash_movements_amount_positive"),
        CheckConstraint("kind IN ('in', 'out')", name="ck_cash_movements_kind"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    shift_id: Mapped[int] = mapped_column(ForeignKey("shifts.id"), index=True)
    kind: Mapped[str] = mapped_column(String(3))
    amount: Mapped[float] = mapped_column(MONEY)
    reason: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[int] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
