"""Authentication helpers migrated from Haris's original auth service.

Passwords remain bcrypt-compatible with existing ShopScope hashes. Session authorization
re-reads active users from PostgreSQL on each request so role changes take effect promptly.
"""
import secrets
from passlib.context import CryptContext
from sqlalchemy import select

from app.models import User

_passwords = CryptContext(schemes=["bcrypt"], deprecated="auto")
_DUMMY_HASH = _passwords.hash("not-a-real-password")


def authenticate_user(db_session, username: str, password: str) -> User | None:
    """Check a username and password inside the current store (see app/tenancy.py)."""
    user = db_session.execute(select(User).where(User.username == username)).scalar_one_or_none()
    if user is None:
        _passwords.verify(password, _DUMMY_HASH)
        return None
    if not _passwords.verify(password, user.hashed_password) or not user.is_active:
        return None
    return user


def change_password(db_session, user: User, current: str, new: str) -> bool:
    """Set a new password after checking the current one. Clears the temporary-password flag."""
    if not _passwords.verify(current, user.hashed_password):
        return False
    user.hashed_password = _passwords.hash(new)
    user.must_change_password = False
    db_session.commit()
    return True


def delete_account(db_session, user: User) -> None:
    """Deactivate and anonymize the account while retaining transaction history."""
    user.username = f"deleted-{user.id}-{secrets.token_hex(6)}"
    user.full_name = "Deleted user"
    user.is_active = False
    db_session.commit()
