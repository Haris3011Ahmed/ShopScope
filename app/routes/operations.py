"""Owner operations: expenses, staff, analytics and appearance.
Attribution: Haris (expenses/staff/analytics); Arslan (appearance/frontend).
"""
from datetime import date, datetime, timedelta, timezone
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Expense, Product, Sale, SaleItem, User
from app.services.expense_service import list_expenses, create_expense, delete_expense
from app.services.user_service import (
    list_users, create_user, update_user, UsernameTakenError,
    UserNotFoundError, SelfChangeError,
)

ops_bp = Blueprint("operations", __name__)


def _guard(roles=("owner",)):
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") not in roles:
        return redirect(url_for("web.index"))
    return None


def _date_arg(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


@ops_bp.route("/expenses", methods=["GET", "POST"])
def expenses():
    denied = _guard()
    if denied:
        return denied
    if request.method == "POST":
        user = session.get("user") or {}
        if user.get("demo") or not user.get("id"):
            flash("Demo sessions cannot create financial records.", "error")
            return redirect(url_for("operations.expenses"))
        category = request.form.get("category", "").strip()
        description = request.form.get("description", "").strip() or None
        try:
            amount = float(request.form.get("amount", ""))
            expense_date = date.fromisoformat(request.form.get("date", ""))
            if not category or len(category) > 100 or not (0 < amount <= 100_000_000):
                raise ValueError
            if description and len(description) > 500:
                raise ValueError
            create_expense(db.session, user["id"], {
                "category": category, "amount": amount,
                "description": description, "date": expense_date,
            })
            flash("Expense recorded.", "success")
            return redirect(url_for("operations.expenses"))
        except (ValueError, TypeError):
            db.session.rollback()
            flash("Enter a valid category, positive amount and date.", "error")
    date_from, date_to = _date_arg(request.args.get("date_from")), _date_arg(request.args.get("date_to"))
    rows = list_expenses(db.session, date_from, date_to)
    total = sum(float(e.amount) for e in rows)
    by_category = {}
    for row in rows:
        by_category[row.category] = by_category.get(row.category, 0) + float(row.amount)
    return render_template("pages/expenses.html", expenses=rows, total=total,
        average=total / len(rows) if rows else 0, highest=max((e.amount for e in rows), default=0),
        by_category=sorted(by_category.items(), key=lambda pair: pair[1], reverse=True),
        date_from=request.args.get("date_from", ""), date_to=request.args.get("date_to", ""), today=date.today().isoformat(),
        active_page="expenses", nav_items=_nav_items())


@ops_bp.post("/expenses/<int:expense_id>/delete")
def expense_delete(expense_id):
    denied = _guard()
    if denied:
        return denied
    expense = db.session.get(Expense, expense_id)
    if expense is None:
        flash("Expense not found.", "error")
    else:
        delete_expense(db.session, expense)
        flash("Expense deleted.", "success")
    return redirect(url_for("operations.expenses"))


@ops_bp.route("/staff", methods=["GET", "POST"])
def staff():
    denied = _guard()
    if denied:
        return denied
    if request.method == "POST":
        try:
            values = {
                "username": request.form.get("username", "").strip(),
                "full_name": request.form.get("full_name", "").strip(),
                "password": request.form.get("password", ""),
                "role": request.form.get("role", ""),
            }
            if not values["username"] or len(values["username"]) > 50:
                raise ValueError("Username is required and must be at most 50 characters.")
            if not values["full_name"] or len(values["full_name"]) > 100:
                raise ValueError("Full name is required and must be at most 100 characters.")
            if len(values["password"]) < 8:
                raise ValueError("Password must contain at least 8 characters.")
            create_user(db.session, values)
            flash("Staff account created.", "success")
            return redirect(url_for("operations.staff"))
        except UsernameTakenError:
            flash("That username is already in use.", "error")
        except ValueError as exc:
            db.session.rollback()
            flash(str(exc) or "Invalid staff details.", "error")
    users = list_users(db.session)
    counts = {role: sum(1 for u in users if u.role == role) for role in ("owner", "cashier", "stock_keeper")}
    return render_template("pages/staff.html", staff=users, active_count=sum(1 for u in users if u.is_active),
        counts=counts, active_page="staff", nav_items=_nav_items())


@ops_bp.post("/staff/<int:user_id>/update")
def staff_update(user_id):
    denied = _guard()
    if denied:
        return denied
    acting_data = session.get("user") or {}
    acting = db.session.get(User, acting_data.get("id")) if acting_data.get("id") else None
    if acting is None:
        flash("A registered owner account is required.", "error")
        return redirect(url_for("operations.staff"))
    changes = {}
    full_name = request.form.get("full_name", "").strip()
    role = request.form.get("role", "")
    if full_name:
        if len(full_name) > 100:
            flash("Full name is too long.", "error")
            return redirect(url_for("operations.staff"))
        changes["full_name"] = full_name
    if role:
        changes["role"] = role
    if request.form.get("toggle_active") == "1":
        target = db.session.get(User, user_id)
        if target:
            changes["is_active"] = not target.is_active
    try:
        update_user(db.session, user_id, changes, acting)
        flash("Staff account updated.", "success")
    except UserNotFoundError:
        flash("Staff account not found.", "error")
    except SelfChangeError:
        flash("You cannot change your own role or deactivate your own account.", "error")
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "error")
    return redirect(url_for("operations.staff"))


@ops_bp.get("/analytics")
def analytics():
    denied = _guard()
    if denied:
        return denied
    sales = list(db.session.execute(select(Sale).order_by(Sale.created_at)).scalars().all())
    products = list(db.session.execute(select(Product).where(Product.is_active.is_(True))).scalars().all())
    expenses = list_expenses(db.session)
    # Use sale-time unit_cost snapshots so historical gross profit is not distorted
    # when the current weighted-average product cost changes later.
    revenue = sum(float(s.total_amount) for s in sales)
    cogs = sum(float(i.unit_cost or 0) * i.quantity for s in sales for i in s.items)
    total_expenses = sum(float(e.amount) for e in expenses)
    gross_profit = revenue - cogs
    inventory_value = sum(float(p.sell_price) * p.stock_quantity for p in products)
    category_revenue, daily_revenue, product_revenue = {}, {}, {}
    for sale in sales:
        day = sale.created_at.date().isoformat() if sale.created_at else "Unknown"
        daily_revenue[day] = daily_revenue.get(day, 0) + float(sale.total_amount)
        for item in sale.items:
            product = item.product
            category = product.category.name if product and product.category else "Uncategorized"
            category_revenue[category] = category_revenue.get(category, 0) + float(item.subtotal)
            key = (product.name if product else f"Product #{item.product_id}", category)
            product_revenue[key] = product_revenue.get(key, 0) + float(item.subtotal)
    top_products = sorted(
        [{"name": k[0], "category": k[1], "revenue": v} for k, v in product_revenue.items()],
        key=lambda x: x["revenue"], reverse=True
    )[:5]
    trend = sorted(daily_revenue.items())[-30:]
    category_data = sorted(category_revenue.items(), key=lambda x: x[1], reverse=True)
    return render_template("pages/analytics.html",
        revenue=revenue, cogs=cogs, gross_profit=gross_profit, total_expenses=total_expenses,
        net_profit=gross_profit-total_expenses, inventory_value=inventory_value,
        category_data=category_data, trend=trend, top_products=top_products,
        low_stock_count=sum(1 for p in products if p.stock_quantity <= p.min_threshold),
        product_count=len(products), active_page="analytics", nav_items=_nav_items())


@ops_bp.route("/appearance", methods=["GET", "POST"])
def appearance():
    denied = _guard(("owner", "cashier", "stock_keeper"))
    if denied:
        return denied
    # The original Zustand persistence key remains supported in the browser.
    return render_template("pages/appearance.html", active_page="appearance", nav_items=_nav_items())


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
