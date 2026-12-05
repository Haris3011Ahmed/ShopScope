"""Purchase receiving pages. Attribution: Yousaf's procurement workflow.
Stock and average-cost mutations use the shared transaction services.
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import select

from app.extensions import db
from app.models import Product, Purchase, User
from app.services.purchase_service import (
    InactiveProductError,
    InvalidQuantityError,
    list_purchases,
    record_purchase,
)
from app.services.stock_service import ProductNotFoundError

purchases_bp = Blueprint("purchases", __name__)


def _guard():
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") not in ("owner", "stock_keeper"):
        return redirect(url_for("web.index"))
    return None


@purchases_bp.route("/purchases", methods=["GET", "POST"])
def index():
    denied = _guard()
    if denied:
        return denied
    active_products = list(db.session.execute(
        select(Product).where(Product.is_active.is_(True)).order_by(Product.name)
    ).scalars().all())

    if request.method == "POST":
        user_data = session.get("user") or {}
        user = db.session.get(User, user_data.get("id")) if user_data.get("id") else None
        if user is None:
            flash("Purchase receiving requires a signed-in staff account. Demo sessions cannot write transactions.", "error")
            return redirect(url_for("purchases.index"))
        try:
            product_id = int(request.form.get("product_id", ""))
            quantity = int(request.form.get("quantity", ""))
            unit_cost = float(request.form.get("unit_cost", ""))
            if not 0 <= unit_cost <= 100_000_000:
                raise ValueError("Unit cost must be between 0 and 100,000,000.")
            supplier = request.form.get("supplier", "").strip() or None
            note = request.form.get("note", "").strip() or None
            if supplier and len(supplier) > 200:
                raise ValueError("Supplier name must be 200 characters or fewer.")
            if note and len(note) > 2000:
                raise ValueError("Purchase note must be 2,000 characters or fewer.")
            record_purchase(db.session, user, {
                "product_id": product_id,
                "quantity": quantity,
                "unit_cost": unit_cost,
                "supplier": supplier,
                "note": note,
            })
            flash("Purchase received. Stock and weighted-average cost have been updated.", "success")
            return redirect(url_for("purchases.index"))
        except InvalidQuantityError:
            db.session.rollback()
            flash("Quantity must be a whole number from 1 to 1,000,000.", "error")
        except ProductNotFoundError:
            db.session.rollback()
            flash("Product not found.", "error")
        except InactiveProductError:
            db.session.rollback()
            flash("That product is archived and cannot receive stock.", "error")
        except (ValueError, TypeError):
            db.session.rollback()
            flash("Enter a valid product, quantity and unit cost.", "error")

    purchases = list_purchases(db.session)
    product_ids = {p.product_id for p in purchases}
    product_map = {}
    if product_ids:
        product_map = {
            p.id: p for p in db.session.execute(
                select(Product).where(Product.id.in_(product_ids))
            ).scalars().all()
        }
    return render_template(
        "pages/purchases.html",
        products=active_products,
        purchases=purchases,
        product_map=product_map,
        active_page="purchases",
        nav_items=_nav_items(),
    )


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
