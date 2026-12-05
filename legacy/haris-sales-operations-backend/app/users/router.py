"""/api/users: owner only (the whole router is protected by require_role("owner"))."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.auth.dependencies import CurrentUser, require_role
from app.core.database import DbSession
from app.users import service
from app.users.schemas import UserCreate, UserOut, UserUpdate

router = APIRouter(
    prefix="/api/users",
    tags=["users"],
    dependencies=[Depends(require_role("owner"))],
)


@router.get("", response_model=list[UserOut])
async def list_users(db: DbSession) -> list[UserOut]:
    users = await service.list_users(db)
    return [UserOut.model_validate(u) for u in users]


@router.post("", response_model=UserOut, status_code=status.HTTP_201_CREATED)
async def create_user(body: UserCreate, db: DbSession) -> UserOut:
    try:
        user = await service.create_user(db, body)
    except service.UsernameTakenError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken"
        ) from None
    return UserOut.model_validate(user)


@router.patch("/{user_id}", response_model=UserOut)
async def update_user(
    user_id: int, body: UserUpdate, db: DbSession, current_user: CurrentUser
) -> UserOut:
    # Only the fields that were actually sent, and never an explicit null.
    changes = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    try:
        user = await service.update_user(db, user_id, changes, current_user)
    except service.UserNotFoundError:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="User not found"
        ) from None
    except service.SelfChangeError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot change your own role or deactivate your own account",
        ) from None
    return UserOut.model_validate(user)
