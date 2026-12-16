"""Staff account administration. Attribution: Haris."""
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from app.models import User, ROLES
from passlib.context import CryptContext

_passwords = CryptContext(schemes=["bcrypt"], deprecated="auto")

class UsernameTakenError(Exception): pass
class UserNotFoundError(Exception): pass
class SelfChangeError(Exception): pass


def list_users(db_session):
    return list(db_session.execute(select(User).where(~User.username.startswith("deleted-")).order_by(User.id)).scalars().all())


def create_user(db_session, values):
    if values["role"] not in ROLES:
        raise ValueError("Invalid role")
    existing = db_session.execute(select(User.id).where(User.username == values["username"]))
    if existing.scalar_one_or_none() is not None:
        raise UsernameTakenError
    user = User(username=values["username"], full_name=values["full_name"],
                hashed_password=_passwords.hash(values["password"]), role=values["role"],
                must_change_password=bool(values.get("temporary_password")))
    db_session.add(user)
    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        raise UsernameTakenError from None
    return user


def update_user(db_session, user_id, changes, acting_user):
    user = db_session.get(User, user_id)
    if user is None:
        raise UserNotFoundError
    if user.id == acting_user.id:
        role_changes = "role" in changes and changes["role"] != user.role
        active_changes = "is_active" in changes and changes["is_active"] != user.is_active
        if role_changes or active_changes:
            raise SelfChangeError
    if "role" in changes and changes["role"] not in ROLES:
        raise ValueError("Invalid role")
    for field, value in changes.items():
        setattr(user, field, value)
    db_session.commit()
    return user
