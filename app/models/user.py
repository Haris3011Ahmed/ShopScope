from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, String, UniqueConstraint, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.business import TenantMixin
from app.models.base import Base

ROLE_OWNER = "owner"
ROLE_CASHIER = "cashier"
ROLE_STOCK_KEEPER = "stock_keeper"
ROLES = (ROLE_OWNER, ROLE_CASHIER, ROLE_STOCK_KEEPER)


class User(TenantMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("role IN ('owner', 'cashier', 'stock_keeper')", name="ck_users_role"),
        # Usernames are unique inside a store; two stores may both have an "ali".
        UniqueConstraint("business_id", "username", name="uq_users_business_username"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50))
    full_name: Mapped[str] = mapped_column(String(100))
    hashed_password: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))
    # Set when an owner creates the account with a temporary password; cleared on first change.
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
