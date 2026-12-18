from flask import Blueprint, current_app, flash, g, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import Business, User
from app.services import store_service
from app.services.auth_service import authenticate_user, change_password, delete_account
from app.services.store_service import SignupError
from app.tenancy import set_current_business

web_bp = Blueprint("web", __name__)

CASHIER, STOCK, OWNER = "cashier", "stock_keeper", "owner"

# Sidebar groups: (section, [(label, path, icon, roles)]). Workers see only what their role can open.
NAV_SECTIONS = [
    ("Sell", [
        ("POS", "/pos", "cart", [CASHIER, OWNER]),
        ("Returns", "/returns", "return", [CASHIER, OWNER]),
        ("Sales history", "/sales", "receipt", [CASHIER, OWNER]),
        ("Customers", "/customers", "user", [CASHIER, OWNER]),
        ("Register", "/register", "wallet", [CASHIER, OWNER]),
    ]),
    ("Stock", [
        ("Catalog", "/inventory", "boxes", [STOCK, OWNER]),
        ("Stock control", "/stock", "clipboard", [STOCK, OWNER]),
        ("Purchases", "/purchases", "package-plus", [STOCK, OWNER]),
        ("Suppliers", "/suppliers", "truck", [STOCK, OWNER]),
    ]),
    ("Business", [
        ("Analytics", "/analytics", "chart", [OWNER]),
        ("Expenses", "/expenses", "dollar", [OWNER]),
        ("Staff", "/staff", "users", [OWNER]),
        ("AI Insights", "/projections", "sparkles", [OWNER]),
        ("Ask ShopScope", "/ask", "message", [OWNER]),
        ("Import Data", "/import", "database", [OWNER]),
        ("Store Settings", "/store", "store", [OWNER]),
    ]),
]
NAV_ITEMS = [item for _, items in NAV_SECTIONS for item in items]


def nav_sections_for(role):
    """The sidebar for one role: sections with at least one page it can open."""
    sections = []
    for section, items in NAV_SECTIONS:
        allowed = [(label, href, icon) for label, href, icon, roles in items if role in roles]
        if allowed:
            sections.append((section, allowed))
    return sections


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
}


@web_bp.before_app_request
def refresh_session_user():
    """Select the signed-in user's store, then refresh their identity from the database.

    Every query after this point only sees that store's rows (app/tenancy.py).
    """
    set_current_business(None)
    stored = session.get("user")
    g.current_user = None
    g.store = None
    if not stored:
        return
    store = db.session.get(Business, stored.get("business_id")) if stored.get("business_id") else None
    if store is None:
        # Signed in before stores existed, or the store is gone: sign in again with a store code.
        session.clear()
        return
    set_current_business(store.id)
    g.store = store_service.store_dict(store)
    if stored.get("demo"):
        if not current_app.config.get("ENABLE_DEMO_LOGIN", False):
            # Demo login was switched off: old guest cookies must stop working.
            session.clear()
            set_current_business(None)
            return
        g.current_user = stored
        return _block_demo_writes()
    user = db.session.get(User, stored.get("id"))
    if user is None or not user.is_active:
        session.clear()
        set_current_business(None)
        g.store = None
        return
    fresh = _session_user(user, store)
    session["user"] = fresh
    g.current_user = fresh
    if user.must_change_password and request.endpoint not in _PASSWORD_CHANGE_ALLOWED:
        return redirect(url_for("web.change_password_page"))


@web_bp.teardown_app_request
def _forget_store(exc):
    set_current_business(None)


def _session_user(user, store):
    return {"id": user.id, "username": user.username, "full_name": user.full_name, "role": user.role,
            "business_id": store.id, "store_code": store.code, "store_name": store.name,
            "must_change_password": bool(user.must_change_password)}


# A user holding a temporary password may only reach these until it is changed.
_PASSWORD_CHANGE_ALLOWED = {"web.change_password_page", "web.logout", "static"}


# Requests a guest demo session may still POST: signing in or out and read-only AI answers.
_DEMO_ALLOWED_POSTS = {
    "web.login", "web.demo_login", "web.logout", "web.delete_my_account", "web.signup",
    "ai.chat_api", "ai.projection_api",
}
_SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _block_demo_writes():
    """Demo sessions act as owner, so every write must be refused centrally."""
    if request.method in _SAFE_METHODS or request.endpoint in _DEMO_ALLOWED_POSTS:
        return None
    if request.endpoint == "returns.index" and request.form.get("action") == "lookup":
        return None
    if request.path.startswith("/api/"):
        return jsonify({"error": "Demo sessions are read-only."}), 403
    flash("Demo sessions are read-only. Sign in with a staff account to make changes.", "error")
    return redirect(url_for("web.index"))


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
        store_code = store_service.normalise_code(request.form.get("store_code"))
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not store_code or not username or not password:
            flash("Enter your store code, username and password.", "error")
            return render_template("auth/login.html", store_code=store_code), 400
        try:
            store = store_service.find_store(db.session, store_code)
            set_current_business(store.id if store else None)
            # With no matching store the lookup still runs (and matches nothing),
            # so a wrong store code takes as long as a wrong password.
            user = authenticate_user(db.session, username, password)
        except SQLAlchemyError:
            db.session.rollback()
            current_app.logger.exception("Login database query failed")
            flash("ShopScope could not reach its database. Please try again.", "error")
            return render_template("auth/login.html", store_code=store_code), 503
        if store is None or user is None:
            flash("Invalid store code, username or password.", "error")
            return render_template("auth/login.html", store_code=store_code), 401
        session.clear()
        session.permanent = True
        session["user"] = _session_user(user, store)
        if user.must_change_password:
            return redirect(url_for("web.change_password_page"))
        return redirect(url_for("web.index"))
    return render_template("auth/login.html", store_code=store_service.normalise_code(request.args.get("store")))


def _signup_choices():
    return {"business_types": store_service.BUSINESS_TYPES, "countries": store_service.COUNTRIES,
            "currencies": store_service.CURRENCIES, "timezones": store_service.TIMEZONES,
            "starter_categories": store_service.STARTER_CATEGORIES}


@web_bp.route("/signup", methods=["GET", "POST"])
def signup():
    """Anyone can register a store. They get a store code to sign in with from then on."""
    if request.method == "POST":
        if request.form.get("website"):
            # Honeypot field that people never see; bots fill it in.
            return redirect(url_for("web.login"))
        try:
            details = store_service.validate_store_details(request.form)
            owner = store_service.validate_owner(request.form)
            store = store_service.register_store(db.session, details, owner,
                                                 starter_categories=request.form.get("starter_categories") == "yes")
        except SignupError as exc:
            db.session.rollback()
            flash(str(exc), "error")
            return render_template("auth/signup.html", form=request.form, **_signup_choices()), 400
        session.clear()
        session["new_store"] = {"code": store.code, "name": store.name, "username": owner[1]}
        return redirect(url_for("web.signup_done"))
    return render_template("auth/signup.html", form={}, **_signup_choices())


@web_bp.get("/signup/done")
def signup_done():
    new_store = session.get("new_store")
    if not new_store:
        return redirect(url_for("web.signup"))
    return render_template("auth/signup_done.html", new_store=new_store)


@web_bp.post("/demo-login")
def demo_login():
    if not current_app.config.get("ENABLE_DEMO_LOGIN", False):
        return redirect(url_for("web.login"))
    store = store_service.find_store(db.session, current_app.config.get("DEMO_STORE_CODE"))
    if store is None:
        flash("The guest demo has no store set up yet (DEMO_STORE_CODE).", "error")
        return redirect(url_for("web.login"))
    session.clear()
    session["user"] = {"id": 0, "username": "guest", "full_name": "Guest Demo", "role": "owner", "demo": True,
                       "business_id": store.id, "store_code": store.code, "store_name": store.name}
    return redirect(url_for("web.index"))


@web_bp.route("/account/password", methods=["GET", "POST"])
def change_password_page():
    user_data = session.get("user") or {}
    if not user_data:
        return redirect(url_for("web.login"))
    if user_data.get("demo"):
        flash("Demo sessions cannot change passwords.", "error")
        return redirect(url_for("web.index"))
    forced = bool(user_data.get("must_change_password"))
    if request.method == "POST":
        user = db.session.get(User, user_data.get("id"))
        current = request.form.get("current_password", "")
        new = request.form.get("new_password", "")
        if user is None:
            session.clear()
            return redirect(url_for("web.login"))
        if len(new) < 8:
            flash("The new password must have at least 8 characters.", "error")
        elif new != request.form.get("new_password_confirm", ""):
            flash("The two new passwords do not match.", "error")
        elif new == current:
            flash("Choose a password that is different from the current one.", "error")
        elif not change_password(db.session, user, current, new):
            flash("The current password is not correct.", "error")
        else:
            session["user"] = {**user_data, "must_change_password": False}
            flash("Password changed.", "success")
            return redirect(url_for("web.index"))
    return render_template("pages/password.html", forced=forced, active_page="password", nav_items=NAV_ITEMS)


@web_bp.route("/store", methods=["GET", "POST"])
def store_settings():
    user_data = session.get("user") or {}
    if not user_data:
        return redirect(url_for("web.login"))
    if user_data.get("role") != "owner":
        return redirect(url_for("web.index"))
    store = db.session.get(Business, user_data.get("business_id"))
    if request.method == "POST":
        try:
            store_service.update_store(db.session, store, store_service.validate_store_details(request.form),
                                       store_service.validate_store_settings(request.form))
            flash("Store settings saved.", "success")
            return redirect(url_for("web.store_settings"))
        except SignupError as exc:
            db.session.rollback()
            flash(str(exc), "error")
    return render_template("pages/store.html", store=store, active_page="store", nav_items=NAV_ITEMS,
                           **_signup_choices())

@web_bp.post("/logout")
def logout():
    code = (session.get("user") or {}).get("store_code")
    session.clear()
    # Keep the store code filled in for the next person at this till.
    return redirect(url_for("web.login", store=code) if code else url_for("web.login"))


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
