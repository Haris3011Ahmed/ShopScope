"""Password hashing, login tokens (JWT) and checking a username/password.

All JWT code lives in `create_access_token` and `decode_access_token` only. Authlib's
`authlib.jose` module is deprecated (removed in Authlib 1.8), so when the team decides
to move to `joserfc`, only these two functions change.
"""

import asyncio
import secrets
from datetime import UTC, datetime, timedelta

from authlib.jose import JoseError, JsonWebToken
from passlib.context import CryptContext
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models import User

_pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
# Only the one algorithm we use is accepted, so "alg: none" tricks are rejected.
_jwt = JsonWebToken([settings.jwt_algorithm])

# Used to spend the same time on unknown usernames as on real ones.
_DUMMY_HASH = _pwd_context.hash("not-a-real-password")


class InvalidTokenError(Exception):
    """The token is missing parts, has a bad signature, or has expired."""


async def hash_password(password: str) -> str:
    # bcrypt is slow on purpose (that is what makes it safe). Running it in a worker
    # thread keeps the server responsive for other requests meanwhile.
    return await asyncio.to_thread(_pwd_context.hash, password)


async def verify_password(password: str, hashed_password: str) -> bool:
    return await asyncio.to_thread(_pwd_context.verify, password, hashed_password)


async def authenticate(db: AsyncSession, username: str, password: str) -> User | None:
    """Return the user if username and password are right and the account is active."""
    result = await db.execute(select(User).where(User.username == username))
    user = result.scalar_one_or_none()
    if user is None:
        await verify_password(password, _DUMMY_HASH)
        return None
    password_ok = await verify_password(password, user.hashed_password)
    if not password_ok or not user.is_active:
        return None
    return user


async def delete_account(db: AsyncSession, user: User) -> None:
    """Deactivate and anonymize an account while retaining transaction history."""
    user.username = f"deleted-{user.id}-{secrets.token_hex(6)}"
    user.full_name = "Deleted user"
    user.is_active = False
    await db.commit()


def create_access_token(user: User, expires_delta: timedelta | None = None) -> str:
    now = datetime.now(UTC)
    if expires_delta is None:
        expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    payload = {
        "sub": str(user.id),
        "role": user.role,
        "iat": int(now.timestamp()),
        "exp": int((now + expires_delta).timestamp()),
    }
    token = _jwt.encode({"alg": settings.jwt_algorithm}, payload, settings.jwt_secret)
    return token.decode("utf-8")


def decode_access_token(token: str) -> dict:
    """Return the token's contents, or raise InvalidTokenError."""
    try:
        claims = _jwt.decode(
            token, settings.jwt_secret, claims_options={"exp": {"essential": True}}
        )
        claims.validate()
    except (JoseError, ValueError, TypeError) as exc:
        raise InvalidTokenError("Invalid or expired token") from exc
    return dict(claims)
