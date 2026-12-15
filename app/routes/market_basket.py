"""Owner-facing C++ market basket analysis over live POS transaction data."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from app.extensions import db
from app.models import User
from app.services.market_basket_service import analyse_market_basket, MarketBasketError
from app.services.sales_import_service import SalesImportError, import_sales, parse_sales_csv

MAX_SALES_IMPORT_BYTES = 10 * 1024 * 1024

basket_bp = Blueprint("market_basket", __name__)


def _owner_guard():
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") != "owner":
        return redirect(url_for("web.index"))
    return None


@basket_bp.get("/insights/basket")
def index():
    denied = _owner_guard()
    if denied:
        return denied

    analysis = None
    error = None
    try:
        # Reads the same PostgreSQL sales/sale_items records used by Analytics.
        # The C++ engine is run against the latest data whenever this page opens.
        analysis = analyse_market_basket(db.session)
    except MarketBasketError as exc:
        error = str(exc)

    return render_template(
        "pages/market_basket.html",
        analysis=analysis,
        error=error,
        active_page="basket",
        nav_items=_nav_items(),
    )


@basket_bp.post("/insights/basket/import")
def import_sales_csv():
    """Add historical sales from a CSV without touching stock or the catalog."""
    denied = _owner_guard()
    if denied:
        return denied
    user_data = session.get("user") or {}
    owner = db.session.get(User, user_data.get("id")) if user_data.get("id") else None
    if owner is None:
        flash("Importing sales requires a signed-in owner account.", "error")
        return redirect(url_for("market_basket.index"))
    upload = request.files.get("file")
    if not upload or not upload.filename:
        flash("Choose a sales CSV file to import.", "error")
        return redirect(url_for("market_basket.index"))
    if not upload.filename.lower().endswith(".csv"):
        flash("Sales imports must be a .csv file.", "error")
        return redirect(url_for("market_basket.index"))
    content = upload.read(MAX_SALES_IMPORT_BYTES + 1)
    if len(content) > MAX_SALES_IMPORT_BYTES:
        flash("File is too large. Maximum size is 10 MB.", "error")
        return redirect(url_for("market_basket.index"))
    try:
        result = import_sales(db.session, parse_sales_csv(content), owner)
    except SalesImportError as exc:
        db.session.rollback()
        flash(str(exc), "error")
        return redirect(url_for("market_basket.index"))
    message = f"Imported {result['receipts']} receipts ({result['lines']} sale lines). Stock was not changed."
    if result["skipped"]:
        message += f" Skipped {result['skipped']} receipts that were already imported."
    flash(message, "success")
    return redirect(url_for("market_basket.index"))


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
