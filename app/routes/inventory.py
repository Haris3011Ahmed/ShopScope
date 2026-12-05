"""Server-rendered catalog and inventory pages.

Contributor attribution: Yousaf's catalog/inventory workstream, integrated into
Haris's shared stock and transaction rules.
"""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.models import Product
from app.services.inventory_service import (
    CategoryExistsError,
    CategoryNotFoundError,
    ProductNotFoundError,
    create_category,
    create_product,
    deactivate_product,
    list_categories,
    list_products,
    update_product,
)

inventory_bp = Blueprint("inventory", __name__)


def _guard():
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") not in ("owner", "stock_keeper"):
        return redirect(url_for("web.index"))
    return None


def _form_values(*, include_stock):
    name = request.form.get("name", "").strip()
    if not name or len(name) > 200:
        raise ValueError("Product name is required (maximum 200 characters).")
    try:
        category_id = int(request.form.get("category_id", ""))
        cost_price = float(request.form.get("cost_price", ""))
        sell_price = float(request.form.get("sell_price", ""))
        min_threshold = int(request.form.get("min_threshold", "0"))
        stock_quantity = int(request.form.get("stock_quantity", "0")) if include_stock else None
    except (TypeError, ValueError):
        raise ValueError("Enter valid category, price, stock and threshold values.") from None
    if any(not 0 <= value <= 100_000_000 for value in (cost_price, sell_price)):
        raise ValueError("Prices must be between 0 and 100,000,000.")
    if not 0 <= min_threshold <= 1_000_000:
        raise ValueError("Low-stock threshold must be between 0 and 1,000,000.")
    values = {
        "name": name,
        "category_id": category_id,
        "cost_price": cost_price,
        "sell_price": sell_price,
        "min_threshold": min_threshold,
    }
    if include_stock:
        if stock_quantity is None or not 0 <= stock_quantity <= 1_000_000:
            raise ValueError("Starting stock must be between 0 and 1,000,000.")
        values["stock_quantity"] = stock_quantity
    return values


@inventory_bp.get("/inventory")
def index():
    denied = _guard()
    if denied:
        return denied
    search = request.args.get("search", "").strip()
    category_raw = request.args.get("category_id", "").strip()
    low_stock_only = request.args.get("low_stock") == "1"
    try:
        category_id = int(category_raw) if category_raw else None
    except ValueError:
        flash("Choose a valid category.", "error")
        return redirect(url_for("inventory.index"))

    products = list_products(
        db.session,
        category_id=category_id,
        search=search or None,
        low_stock_only=low_stock_only,
    )
    categories = list_categories(db.session)
    low_stock_count = len(list_products(db.session, low_stock_only=True))
    inventory_value = sum((p.sell_price or 0) * (p.stock_quantity or 0) for p in products)
    return render_template(
        "pages/inventory.html",
        products=products,
        categories=categories,
        search=search,
        selected_category=category_raw,
        low_stock_only=low_stock_only,
        low_stock_count=low_stock_count,
        inventory_value=inventory_value,
        active_page="inventory",
        nav_items=_nav_items(),
    )


@inventory_bp.route("/inventory/products/new", methods=["GET", "POST"])
def create():
    denied = _guard()
    if denied:
        return denied
    categories = list_categories(db.session)
    if request.method == "POST":
        try:
            create_product(db.session, _form_values(include_stock=True))
            flash("Product added to your catalog.", "success")
            return redirect(url_for("inventory.index"))
        except (ValueError, CategoryNotFoundError) as exc:
            db.session.rollback()
            flash(str(exc) or "The selected category does not exist.", "error")
    return render_template("pages/product_form.html", product=None, categories=categories,
                           active_page="inventory", nav_items=_nav_items())


@inventory_bp.route("/inventory/products/<int:product_id>/edit", methods=["GET", "POST"])
def edit(product_id):
    denied = _guard()
    if denied:
        return denied
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        flash("Product not found.", "error")
        return redirect(url_for("inventory.index"))
    categories = list_categories(db.session)
    if request.method == "POST":
        try:
            update_product(db.session, product_id, _form_values(include_stock=False))
            flash("Product details updated.", "success")
            return redirect(url_for("inventory.index"))
        except (ValueError, CategoryNotFoundError) as exc:
            db.session.rollback()
            flash(str(exc) or "The selected category does not exist.", "error")
    return render_template("pages/product_form.html", product=product, categories=categories,
                           active_page="inventory", nav_items=_nav_items())


@inventory_bp.post("/inventory/products/<int:product_id>/delete")
def delete(product_id):
    denied = _guard()
    if denied:
        return denied
    try:
        deactivate_product(db.session, product_id)
        flash("Product archived. Transaction history remains intact.", "success")
    except ProductNotFoundError:
        db.session.rollback()
        flash("Product not found.", "error")
    return redirect(url_for("inventory.index"))


@inventory_bp.post("/inventory/categories")
def add_category():
    denied = _guard()
    if denied:
        return denied
    try:
        create_category(db.session, request.form.get("name", ""))
        flash("Category created.", "success")
    except ValueError as exc:
        db.session.rollback()
        flash(str(exc), "error")
    except CategoryExistsError:
        db.session.rollback()
        flash("That category already exists.", "error")
    return redirect(url_for("inventory.index"))


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
