"""Database work for staff accounts. Each function commits once at the end."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.auth.service import hash_password
from app.models import User
from app.users.schemas import UserCreate


class UsernameTakenError(Exception):
    pass


class UserNotFoundError(Exception):
    pass


class SelfChangeError(Exception):
    """An owner tried to change their own role or deactivate themselves."""


async def list_users(db: AsyncSession) -> list[User]:
    result = await db.execute(
        select(User).where(~User.username.startswith("deleted-")).order_by(User.id)
    )
    return list(result.scalars().all())


async def create_user(db: AsyncSession, data: UserCreate) -> User:
    taken = await db.execute(select(User.id).where(User.username == data.username))
    if taken.scalar_one_or_none() is not None:
        raise UsernameTakenError

    user = User(
        username=data.username,
        full_name=data.full_name,
        hashed_password=await hash_password(data.password),
        role=data.role,
    )
    db.add(user)
    try:
        await db.commit()
    except IntegrityError:
        # Two requests created the same username at the same moment.
        await db.rollback()
        raise UsernameTakenError from None
    return user


async def update_user(
    db: AsyncSession, user_id: int, changes: dict, acting_user: User
) -> User:
    user = await db.get(User, user_id)
    if user is None:
        raise UserNotFoundError

    # An owner may not demote or deactivate THEMSELVES. This guarantees there is always
    # at least one active owner (the person making the request).
    if user.id == acting_user.id:
        role_changes = "role" in changes and changes["role"] != user.role
        active_changes = "is_active" in changes and changes["is_active"] != user.is_active
        if role_changes or active_changes:
            raise SelfChangeError

    for field, value in changes.items():
        setattr(user, field, value)
    await db.commit()
    return user
