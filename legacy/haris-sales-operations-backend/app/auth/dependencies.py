"""SHARED CONTRACT: other modules import `get_current_user` and `require_role` from here.

get_current_user  -> the logged-in User (401 if the token is missing, bad or expired)
require_role(...) -> allows only the listed roles (403 otherwise)
CurrentUser       -> shortcut for a route parameter:  async def route(user: CurrentUser)
"""

from typing import Annotated

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.auth.service import InvalidTokenError, decode_access_token
from app.core.database import DbSession
from app.models import ROLES, User

bearer_scheme = HTTPBearer(auto_error=False)


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail=detail,
        headers={"WWW-Authenticate": "Bearer"},
    )


async def get_current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer_scheme)],
    db: DbSession,
) -> User:
    if credentials is None:
        raise _unauthorized("Not authenticated")
    try:
        payload = decode_access_token(credentials.credentials)
        user_id = int(payload["sub"])
    except (InvalidTokenError, KeyError, ValueError):
        raise _unauthorized("Invalid or expired token") from None
    # The role is read from the database, not from the token, so a role change or a
    # deactivation takes effect immediately.
    user = await db.get(User, user_id)
    if user is None or not user.is_active:
        raise _unauthorized("Invalid or expired token")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_role(*roles: str):
    """Build a dependency that only lets the given roles through.

    require_role("owner")                  -> owner only
    require_role("cashier", "owner")       -> cashier or owner
    """
    for role in roles:
        if role not in ROLES:
            raise ValueError(f"Unknown role {role!r}. Valid roles: {ROLES}")

    async def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Forbidden")
        return user

    return checker
