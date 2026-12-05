"""Owner-managed operating expense ledger. Attribution: Haris."""
import datetime as dt
from sqlalchemy import select
from app.models import Expense


def list_expenses(db_session, date_from=None, date_to=None):
    query = select(Expense)
    if date_from is not None:
        query = query.where(Expense.date >= date_from)
    if date_to is not None:
        query = query.where(Expense.date <= date_to)
    return list(db_session.execute(query.order_by(Expense.date.desc(), Expense.id.desc())).scalars().all())


def get_expense(db_session, expense_id):
    return db_session.get(Expense, expense_id)


def create_expense(db_session, user_id, values):
    expense = Expense(**dict(values), created_by=user_id)
    db_session.add(expense)
    db_session.commit()
    return expense


def update_expense(db_session, expense, changes):
    for field, value in changes.items():
        setattr(expense, field, value)
    db_session.commit()
    return expense


def delete_expense(db_session, expense):
    db_session.delete(expense)
    db_session.commit()
