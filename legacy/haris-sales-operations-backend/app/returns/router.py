"""/api/returns — customer returns (cashier or owner)."""

from typing import Annotated

from fastapi import APIRouter, Depends, status

from app.auth.dependencies import require_role
from app.core.database import DbSession
from app.models import User
from app.returns import service
from app.returns.schemas import ReturnCreate, ReturnOut

router = APIRouter(prefix="/api/returns", tags=["returns"])

ReturnsUser = Annotated[User, Depends(require_role("cashier", "owner"))]


@router.post("", response_model=ReturnOut, status_code=status.HTTP_201_CREATED)
async def create_return(data: ReturnCreate, user: ReturnsUser, db: DbSession) -> ReturnOut:
    return await service.create_return(db, user, data)


@router.get("", response_model=list[ReturnOut])
async def list_returns(
    _: ReturnsUser, db: DbSession, sale_id: int | None = None
) -> list[ReturnOut]:
    return await service.list_returns(db, sale_id)
