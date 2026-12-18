"""Catalog pages: products, photos, categories and each product's analytics.

Contributor attribution: Yousaf's catalog/inventory workstream, integrated into
Haris's shared stock and transaction rules.
"""
from flask import Blueprint, Response, abort, flash, redirect, render_template, request, url_for
from sqlalchemy import select

from app.extensions import db
from app.models import Product, ProductImage
from app.routes.helpers import acting_user, csv_response, guard, lead_time_days, store
from app.services.analytics_service import AnalyticsError, product_analytics
from app.services.image_service import ImageError, process_upload, remove_product_image, set_product_image
from app.services.inventory_service import (
    CategoryExistsError,
    CategoryNotFoundError,
    DuplicateCodeError,
    ProductNotFoundError,
    create_category,
    create_product,
    deactivate_product,
    list_categories,
    list_products,
    update_product,
)
from app.services.partner_service import list_suppliers
from app.services.purchase_service import list_purchases
from app.services.stock_service import movement_history
from app.services.store_service import store_timezone

inventory_bp = Blueprint("inventory", __name__)
UNITS = ["pcs", "pack", "box", "kg", "g", "litre", "ml", "metre", "pair", "dozen"]
ROLES = ("owner", "stock_keeper")


def _code(name, label):
    value = "".join(request.form.get(name, "").split())
    if len(value) > 64:
        raise ValueError(f"{label} must be at most 64 characters.")
    return value or None


def _form_values(*, include_stock):
    name = request.form.get("name", "").strip()
    if not name or len(name) > 200:
        raise ValueError("Product name is required (maximum 200 characters).")
    try:
        category_id = int(request.form.get("category_id", ""))
        cost_price = float(request.form.get("cost_price", ""))
        sell_price = float(request.form.get("sell_price", ""))
        min_threshold = int(request.form.get("min_threshold", "0") or 0)
        tax_rate = float(request.form.get("tax_rate", "0") or 0)
        stock_quantity = int(request.form.get("stock_quantity", "0") or 0) if include_stock else None
    except (TypeError, ValueError):
        raise ValueError("Enter valid category, price, stock and threshold values.") from None
    if any(not 0 <= value <= 100_000_000 for value in (cost_price, sell_price)):
        raise ValueError("Prices must be between 0 and 100,000,000.")
    if not 0 <= min_threshold <= 1_000_000:
        raise ValueError("Low-stock threshold must be between 0 and 1,000,000.")
    if not 0 <= tax_rate <= 100:
        raise ValueError("Tax rate must be between 0% and 100%.")
    unit = request.form.get("unit", "pcs")
    if unit not in UNITS:
        raise ValueError("Choose a unit.")
    supplier_raw = request.form.get("supplier_id", "")
    values = {
        "name": name,
        "category_id": category_id,
        "cost_price": cost_price,
        "sell_price": sell_price,
        "min_threshold": min_threshold,
        "tax_rate": tax_rate,
        "unit": unit,
        "sku": _code("sku", "SKU"),
        "barcode": _code("barcode", "Barcode"),
        "supplier_id": int(supplier_raw) if supplier_raw.isdigit() else None,
    }
    if include_stock:
        if stock_quantity is None or not 0 <= stock_quantity <= 1_000_000:
            raise ValueError("Starting stock must be between 0 and 1,000,000.")
        values["stock_quantity"] = stock_quantity
    return values


def _uploaded_image():
    upload = request.files.get("image")
    if upload is None or not upload.filename:
        return None
    return upload.read()


@inventory_bp.get("/inventory")
def index():
    denied = guard(*ROLES)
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

    products = list_products(db.session, category_id=category_id, search=search or None, low_stock_only=low_stock_only)
    if request.args.get("format") == "csv":
        return csv_response("catalog.csv",
                            ["name", "sku", "barcode", "category", "unit", "cost_price", "sell_price", "tax_rate",
                             "stock_quantity", "min_threshold", "stock_value_at_cost"],
                            [[p.name, p.sku or "", p.barcode or "", p.category.name if p.category else "", p.unit,
                              round(float(p.cost_price or 0), 4), float(p.sell_price), float(p.tax_rate or 0),
                              p.stock_quantity, p.min_threshold,
                              round(float(p.cost_price or 0) * p.stock_quantity, 2)] for p in products])
    categories = list_categories(db.session)
    low_stock = list_products(db.session, low_stock_only=True)
    inventory_value = sum((p.cost_price or 0) * (p.stock_quantity or 0) for p in products)
    retail_value = sum((p.sell_price or 0) * (p.stock_quantity or 0) for p in products)
    return render_template(
        "pages/inventory.html",
        products=products,
        categories=categories,
        search=search,
        selected_category=category_raw,
        low_stock_only=low_stock_only,
        low_stock=low_stock,
        low_stock_count=len(low_stock),
        inventory_value=inventory_value,
        retail_value=retail_value,
        active_page="inventory",
    )


def _form_page(product):
    current = store()
    return render_template("pages/product_form.html", product=product, categories=list_categories(db.session),
                           suppliers=list_suppliers(db.session), units=UNITS,
                           default_tax=float(current.default_tax_rate or 0) if current else 0.0,
                           form=request.form if request.method == "POST" else None, active_page="inventory")


@inventory_bp.route("/inventory/products/new", methods=["GET", "POST"])
def create():
    denied = guard(*ROLES)
    if denied:
        return denied
    if request.method == "POST":
        try:
            product = create_product(db.session, _form_values(include_stock=True), user=acting_user(),
                                     image=_uploaded_image())
            flash(f"{product.name} added to your catalog.", "success")
            if request.form.get("next") == "another":
                return redirect(url_for("inventory.create"))
            return redirect(url_for("inventory.index"))
        except (ValueError, CategoryNotFoundError, ImageError) as exc:
            db.session.rollback()
            flash(str(exc) or "The selected category does not exist.", "error")
    return _form_page(None)


@inventory_bp.route("/inventory/products/<int:product_id>/edit", methods=["GET", "POST"])
def edit(product_id):
    denied = guard(*ROLES)
    if denied:
        return denied
    product = db.session.get(Product, product_id)
    if product is None or not product.is_active:
        flash("Product not found.", "error")
        return redirect(url_for("inventory.index"))
    if request.method == "POST":
        try:
            image = _uploaded_image()
            if image:
                process_upload(image)  # check the photo before changing anything
            update_product(db.session, product_id, _form_values(include_stock=False))
            if image:
                set_product_image(db.session, product, image)
            elif request.form.get("remove_image") == "1":
                remove_product_image(db.session, product)
            flash("Product details updated.", "success")
            return redirect(url_for("inventory.detail", product_id=product_id))
        except (ValueError, CategoryNotFoundError, ImageError, DuplicateCodeError) as exc:
            db.session.rollback()
            flash(str(exc) or "The selected category does not exist.", "error")
    return _form_page(product)


@inventory_bp.get("/inventory/products/<int:product_id>/image")
def image(product_id):
    """Product photo. Any signed-in member of the store may see it (cashiers see photos at the till)."""
    denied = guard("owner", "stock_keeper", "cashier")
    if denied:
        abort(404)
    row = db.session.get(ProductImage, product_id)
    if row is None:
        abort(404)
    response = Response(row.data, mimetype=row.content_type)
    # The URL carries the image version (?v=...), so browsers may keep it for a long time.
    response.headers["Cache-Control"] = "private, max-age=31536000, immutable"
    return response


@inventory_bp.get("/inventory/products/<int:product_id>")
def detail(product_id):
    denied = guard(*ROLES)
    if denied:
        return denied
    product = db.session.get(Product, product_id)
    if product is None:
        flash("Product not found.", "error")
        return redirect(url_for("inventory.index"))
    days = request.args.get("days", "90")
    days = int(days) if days in ("30", "90", "180", "365") else 90
    try:
        analytics = product_analytics(db.session, product, store_timezone(), days=days, lead_time_days=lead_time_days())
    except AnalyticsError as exc:
        flash(f"Product analytics are unavailable: {exc}", "error")
        analytics = None
    purchases = list_purchases(db.session, product_id=product_id, limit=12)
    return render_template("pages/product_detail.html", product=product, analytics=analytics, days=days,
                           purchases=purchases, movements=movement_history(db.session, product_id, limit=25),
                           lead_time=lead_time_days(), active_page="inventory")


@inventory_bp.post("/inventory/products/<int:product_id>/delete")
def delete(product_id):
    denied = guard(*ROLES)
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
    denied = guard(*ROLES)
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
    target = request.form.get("next", "")
    # Only return to a page on this site.
    return redirect(target if target.startswith("/") and not target.startswith("//") else url_for("inventory.index"))


@inventory_bp.get("/api/products/lookup")
def lookup():
    """Find one active product by exact barcode or SKU (for scanners outside the POS grid)."""
    denied = guard("owner", "stock_keeper", "cashier")
    if denied:
        return {"error": "Sign in first."}, 401
    code = "".join(request.args.get("code", "").split())
    if not code:
        return {"found": False}
    product = db.session.execute(select(Product).where(Product.is_active.is_(True),
                                                       (Product.barcode == code) | (Product.sku == code))).scalars().first()
    if product is None:
        return {"found": False}
    return {"found": True, "id": product.id, "name": product.name, "price": float(product.sell_price),
            "stock": product.stock_quantity}
