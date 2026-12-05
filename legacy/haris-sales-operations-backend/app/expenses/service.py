"""Business expense log. Unrelated to stock."""

import datetime as dt

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.expenses.schemas import ExpenseCreate
from app.models import Expense


async def list_expenses(
    db: AsyncSession, date_from: dt.date | None = None, date_to: dt.date | None = None
) -> list[Expense]:
    query = select(Expense)
    if date_from is not None:
        query = query.where(Expense.date >= date_from)
    if date_to is not None:
        query = query.where(Expense.date <= date_to)
    result = await db.execute(query.order_by(Expense.date.desc(), Expense.id.desc()))
    return list(result.scalars().all())


async def get_expense(db: AsyncSession, expense_id: int) -> Expense | None:
    return await db.get(Expense, expense_id)


async def create_expense(db: AsyncSession, user_id: int, data: ExpenseCreate) -> Expense:
    expense = Expense(**data.model_dump(), created_by=user_id)
    db.add(expense)
    await db.commit()
    await db.refresh(expense)
    return expense


async def update_expense(db: AsyncSession, expense: Expense, changes: dict) -> Expense:
    for field, value in changes.items():
        setattr(expense, field, value)
    await db.commit()
    await db.refresh(expense)
    return expense


async def delete_expense(db: AsyncSession, expense: Expense) -> None:
    await db.delete(expense)
    await db.commit()
