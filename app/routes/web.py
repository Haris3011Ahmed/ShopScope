from flask import Blueprint, current_app, flash, g, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import User
from app.services.auth_service import authenticate_user, delete_account

web_bp = Blueprint("web", __name__)

NAV_ITEMS = [
    ("Import Data", "/import", "database", ["owner"]),
    ("POS", "/pos", "cart", ["cashier", "owner"]),
    ("Returns", "/returns", "return", ["cashier", "owner"]),
    ("Catalog", "/inventory", "boxes", ["stock_keeper", "owner"]),
    ("Purchases", "/purchases", "package-plus", ["stock_keeper", "owner"]),
    ("Expenses", "/expenses", "receipt", ["owner"]),
    ("Staff", "/staff", "users", ["owner"]),
    ("Analytics", "/analytics", "chart", ["owner"]),
    ("Product Pair Insights", "/insights/basket", "chart-no-axes-combined", ["owner"]),
    ("AI Insights", "/projections", "sparkles", ["owner"]),
    ("Ask ShopScope", "/ask", "message", ["owner"]),
    ("Appearance", "/appearance", "palette", ["owner", "cashier", "stock_keeper"]),
]

PAGE_INFO = {
    "import": ("Import Data", "Bring your existing store records into ShopScope."),
    "pos": ("Point of Sale", "Build a sale, take payment, and issue a receipt."),
    "returns": ("Returns", "Review and process returned items."),
    "inventory": ("Catalog", "Manage products, categories, pricing, and stock."),
    "purchases": ("Purchases", "Record incoming stock and supplier purchases."),
    "expenses": ("Expenses", "Track operating expenses and spending."),
    "staff": ("Staff", "Manage your team and access permissions."),
    "analytics": ("Analytics", "Understand sales, inventory, and store performance."),
    "projections": ("AI Insights", "Explore data-grounded business projections."),
    "ask": ("Ask ShopScope", "Ask questions about your store operations."),
    "appearance": ("Appearance", "Personalize the look and feel of ShopScope."),
}


@web_bp.before_app_request
def refresh_session_user():
    """Refresh the stored identity from the database on every authenticated request."""
    stored = session.get("user")
    g.current_user = None
    if not stored:
        return
    if stored.get("demo"):
        g.current_user = stored
        return
    user = db.session.get(User, stored.get("id"))
    if user is None or not user.is_active:
        session.clear()
        return
    fresh = {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role}
    session["user"] = fresh
    g.current_user = fresh


def _role():
    return (g.get("current_user") or session.get("user") or {}).get("role")


def _allowed(roles):
    return bool(session.get("user")) and _role() in roles

@web_bp.get("/")
def index():
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    destination = {"cashier": "pos", "stock_keeper": "inventory"}.get(user.get("role"), "analytics")
    return redirect(url_for("web.page", page=destination))

@web_bp.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Enter your username and password.", "error")
            return render_template("auth/login.html"), 400
        try:
            user = authenticate_user(db.session, username, password)
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Login database query failed")
            flash("ShopScope could not reach its database. Please try again.", "error")
            return render_template("auth/login.html"), 503
        if user is None:
            flash("Invalid username or password.", "error")
            return render_template("auth/login.html"), 401
        session.clear()
        session.permanent = True
        session["user"] = {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role}
        return redirect(url_for("web.index"))
    return render_template("auth/login.html")

@web_bp.post("/demo-login")
def demo_login():
    if not current_app.config.get("ENABLE_DEMO_LOGIN", False):
        return redirect(url_for("web.login"))
    session.clear()
    session["user"] = {"id": 0, "username": "guest", "full_name": "Guest Demo", "role": "owner", "demo": True}
    return redirect(url_for("web.index"))

@web_bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("web.login"))


@web_bp.post("/account/delete")
def delete_my_account():
    user_data = session.get("user") or {}
    if not user_data or user_data.get("demo"):
        session.clear()
        return redirect(url_for("web.login"))
    user = db.session.get(User, user_data.get("id"))
    if user is not None and user.is_active:
        delete_account(db.session, user)
    session.clear()
    flash("Your account has been deactivated. Transaction history has been retained.", "success")
    return redirect(url_for("web.login"))

@web_bp.get("/<page>")
def page(page):
    if page not in PAGE_INFO:
        return redirect(url_for("web.index"))
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    nav_item = next((item for item in NAV_ITEMS if item[1] == "/" + page), None)
    if nav_item and user.get("role") not in nav_item[3]:
        return redirect(url_for("web.index"))
    title, description = PAGE_INFO[page]
    return render_template("pages/migration_placeholder.html", page_title=title, page_description=description, active_page=page, nav_items=NAV_ITEMS)
