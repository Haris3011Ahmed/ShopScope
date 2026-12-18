"""Owner operations: expenses, staff and analytics.
Attribution: Haris (expenses/staff/analytics); Arslan (frontend).
"""
from datetime import date
from flask import Blueprint, flash, redirect, render_template, request, session, url_for

from sqlalchemy.exc import ProgrammingError

from app.extensions import db
from app.models import Expense, User
from app.services.expense_service import list_expenses, create_expense, delete_expense
from app.services.user_service import (
    list_users, create_user, update_user, UsernameTakenError,
    UserNotFoundError, SelfChangeError,
)
from sqlalchemy import select

from app.models import Customer
from app.routes.helpers import csv_response, lead_time_days
from app.services import analytics_charts
from app.services.analytics_service import AnalyticsError, store_analytics
from app.services.engine import EngineUnavailableError
from app.services.store_service import store_timezone
from app.services.stock_age_service import oldest_stock, run_costing

PERIOD_LABELS = [("7", "7 days"), ("30", "30 days"), ("90", "90 days"), ("365", "12 months"), ("all", "All time")]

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
    amounts = [float(row.amount) for row in rows]
    total = round(sum(amounts), 2)
    by_category = {}
    for row in rows:
        by_category[row.category] = by_category.get(row.category, 0.0) + float(row.amount)
    return render_template("pages/expenses.html", expenses=rows, total=total,
        average=round(total / len(amounts), 2) if amounts else 0.0, highest=max(amounts, default=0.0),
        by_category=sorted(by_category.items(), key=lambda item: item[1], reverse=True),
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
                # Owners hand out a temporary password; the new member picks their own at first sign-in.
                "temporary_password": True,
            }
            if not values["username"] or len(values["username"]) > 50:
                raise ValueError("Username is required and must be at most 50 characters.")
            if not values["full_name"] or len(values["full_name"]) > 100:
                raise ValueError("Full name is required and must be at most 100 characters.")
            if len(values["password"]) < 8:
                raise ValueError("Password must contain at least 8 characters.")
            create_user(db.session, values)
            flash(f"Account created. {values['full_name']} signs in with store code "
                  f"{session['user'].get('store_code', '')}, username {values['username']} and the temporary "
                  "password, then chooses their own.", "success")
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
    period = request.args.get("period", "30")
    if period not in dict(PERIOD_LABELS):
        period = "30"
    try:
        data = store_analytics(db.session, period, store_timezone(), lead_time_days=lead_time_days())
    except (AnalyticsError, EngineUnavailableError) as exc:
        db.session.rollback()
        flash(f"Analytics could not be worked out: {exc}", "error")
        return redirect(url_for("web.index"))
    names = dict(db.session.execute(select(Customer.id, Customer.name)).all())
    aged_stock, metrics_computed_at = oldest_stock(db.session)
    return render_template("pages/analytics.html", **data, periods=PERIOD_LABELS, charts=analytics_charts.build(data, names),
        aged_stock=aged_stock, metrics_computed_at=metrics_computed_at,
        active_page="analytics", nav_items=_nav_items())


@ops_bp.get("/analytics/products.csv")
def analytics_export():
    """Every product's performance for the chosen period, as a spreadsheet."""
    denied = _guard()
    if denied:
        return denied
    period = request.args.get("period", "30")
    if period not in dict(PERIOD_LABELS):
        period = "30"
    data = store_analytics(db.session, period, store_timezone(), lead_time_days=lead_time_days())
    rows = sorted(data["products"], key=lambda p: p["revenue"], reverse=True)
    return csv_response(f"product-performance-{period}.csv",
        ["Product", "SKU", "Category", "In stock", "Units sold", "Units returned", "Net sales", "Gross profit",
         "Margin %", "ABC class", "Sell-through %", "Average per day", "Forecast next 30 days", "Days of cover",
         "Reorder point", "Suggested order", "Days since last sale", "Status"],
        ([p["name"], p["sku"] or "", p["category"], p["stock"], p["units"], p["returned"], p["revenue"],
          p["gross_profit"], p["margin"], p["abc"], p["sell_through"], p["daily_demand"], p["forecast_30"],
          "" if p["days_of_cover"] is None else p["days_of_cover"], p["reorder_point"], p["suggested_order"],
          "" if p["days_since_sale"] is None else p["days_since_sale"], p["status_label"]] for p in rows))


@ops_bp.post("/analytics/recalculate")
def analytics_recalculate():
    """Run the C++ costing module now instead of waiting for the nightly run."""
    denied = _guard()
    if denied:
        return denied
    try:
        count = run_costing(db.session)
        flash(f"Stock age recalculated for {count} products.", "success")
    except EngineUnavailableError as exc:
        db.session.rollback()
        flash(str(exc), "error")
    except ProgrammingError:
        # product_metrics is created by migration c7d2e4f6a8b1; say so instead of a blank 500 page.
        db.session.rollback()
        flash("Stock age can't be saved yet: the database is missing the product_metrics table. "
              "Run `flask --app api.index db upgrade` against the production database, then try again.", "error")
    return redirect(url_for("operations.analytics", period=request.form.get("period", "30")))


@ops_bp.get("/appearance")
def appearance():
    """The Appearance page was replaced by the light/dark switch in the top bar."""
    return redirect(url_for("web.index"))


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
