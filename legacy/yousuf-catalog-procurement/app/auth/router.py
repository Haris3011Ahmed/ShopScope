from fastapi import APIRouter, HTTPException, status

from app.auth import service
from app.auth.dependencies import CurrentUser
from app.auth.schemas import LoginRequest, LoginResponse, MessageOut, UserBrief
from app.core.database import DbSession

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", response_model=LoginResponse)
async def login(body: LoginRequest, db: DbSession) -> LoginResponse:
    user = await service.authenticate(db, body.username, body.password)
    if user is None:
        # Same message for "no such user" and "wrong password" so nothing is leaked.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid username or password"
        )
    return LoginResponse(
        access_token=service.create_access_token(user),
        user=UserBrief.model_validate(user),
    )


@router.get("/me", response_model=UserBrief)
async def me(user: CurrentUser) -> UserBrief:
    return UserBrief.model_validate(user)


@router.delete("/account", status_code=status.HTTP_204_NO_CONTENT)
async def delete_account(user: CurrentUser, db: DbSession) -> None:
    await service.delete_account(db, user)


@router.post("/logout", response_model=MessageOut)
async def logout() -> MessageOut:
    # Tokens are stateless, so there is nothing to cancel on the server.
    # The frontend just deletes its stored token.
    return MessageOut(detail="Logged out")
