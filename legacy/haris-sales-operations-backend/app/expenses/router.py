"""/api/expenses — owner only."""

import datetime as dt
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status

from app.auth.dependencies import require_role
from app.core.database import DbSession
from app.expenses import service
from app.expenses.schemas import ExpenseCreate, ExpenseOut, ExpenseUpdate
from app.models import Expense, User

router = APIRouter(prefix="/api/expenses", tags=["expenses"])

OwnerUser = Annotated[User, Depends(require_role("owner"))]


async def _load(db: DbSession, expense_id: int) -> Expense:
    expense = await service.get_expense(db, expense_id)
    if expense is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expense not found")
    return expense


@router.get("", response_model=list[ExpenseOut])
async def list_expenses(
    _: OwnerUser,
    db: DbSession,
    date_from: dt.date | None = None,
    date_to: dt.date | None = None,
) -> list[Expense]:
    return await service.list_expenses(db, date_from, date_to)


@router.post("", response_model=ExpenseOut, status_code=status.HTTP_201_CREATED)
async def create_expense(data: ExpenseCreate, user: OwnerUser, db: DbSession) -> Expense:
    return await service.create_expense(db, user.id, data)


@router.patch("/{expense_id}", response_model=ExpenseOut)
async def update_expense(
    expense_id: int, data: ExpenseUpdate, _: OwnerUser, db: DbSession
) -> Expense:
    expense = await _load(db, expense_id)
    return await service.update_expense(db, expense, data.model_dump(exclude_unset=True))


@router.delete("/{expense_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_expense(expense_id: int, _: OwnerUser, db: DbSession) -> Response:
    expense = await _load(db, expense_id)
    await service.delete_expense(db, expense)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
