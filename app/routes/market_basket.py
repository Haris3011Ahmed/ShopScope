"""Owner-facing C++ market basket analysis over live POS transaction data."""
from flask import Blueprint, redirect, render_template, session, url_for
from app.extensions import db
from app.services.market_basket_service import analyse_market_basket, MarketBasketError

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


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
