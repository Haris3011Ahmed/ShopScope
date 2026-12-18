"""Owner-only catalog replacement importer. Attribution: Haris."""
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import delete
from app.extensions import db
from app.models import (Category, Product, ProductImage, ProductMetric, Purchase, PurchaseOrder, PurchaseOrderItem,
                        Return, ReturnItem, Sale, SaleItem, StockAdjustment, User)
from app.services.import_parser import ImportParseError, parse_import_file
from app.services.sales_import_service import SalesImportError, import_sales, parse_sales_csv

importer_bp = Blueprint("importer", __name__)
MAX_IMPORT_BYTES = 10 * 1024 * 1024


def _guard():
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") != "owner":
        return redirect(url_for("web.index"))
    return None


@importer_bp.route("/import", methods=["GET", "POST"])
def index():
    denied = _guard()
    if denied:
        return denied
    summary = None
    if request.method == "POST":
        upload = request.files.get("file")
        confirmed = request.form.get("confirm_replace") == "yes"
        if not upload or not upload.filename:
            flash("Choose a CSV or XLSX file to import.", "error")
        elif not confirmed:
            flash("Confirm that you understand this operation replaces the current catalog and clears product-linked transaction history.", "error")
        else:
            content = upload.read(MAX_IMPORT_BYTES + 1)
            if not content:
                flash("The uploaded file is empty.", "error")
            elif len(content) > MAX_IMPORT_BYTES:
                flash("File is too large. Maximum size is 10 MB.", "error")
            else:
                try:
                    parsed = parse_import_file(upload.filename, content)
                    if len(parsed.products) > 10000:
                        raise ImportParseError("The import is limited to 10,000 products.")
                    # Match the original importer semantics: retain users and expenses,
                    # replace catalog and clear product-linked sales/returns/purchases.
                    db.session.execute(delete(ReturnItem))
                    db.session.execute(delete(Return))
                    db.session.execute(delete(SaleItem))
                    db.session.execute(delete(Sale))
                    db.session.execute(delete(Purchase))
                    db.session.execute(delete(PurchaseOrderItem))
                    db.session.execute(delete(PurchaseOrder))
                    db.session.execute(delete(StockAdjustment))
                    db.session.execute(delete(ProductImage))
                    db.session.execute(delete(ProductMetric))
                    db.session.execute(delete(Product))
                    db.session.execute(delete(Category))
                    category_map = {}
                    for name in parsed.categories:
                        category = Category(name=name)
                        db.session.add(category)
                        category_map[name.lower()] = category
                    db.session.flush()
                    for row in parsed.products:
                        db.session.add(Product(
                            name=row.name, category_id=category_map[row.category.lower()].id,
                            cost_price=row.cost_price, sell_price=row.sell_price,
                            stock_quantity=row.stock_quantity, min_threshold=row.min_threshold,
                            is_active=row.is_active,
                        ))
                    db.session.commit()
                    summary = {"categories": len(parsed.categories), "products": len(parsed.products)}
                    flash(f"Imported {summary['products']} products across {summary['categories']} categories. Product-linked transaction history was replaced.", "success")
                except ImportParseError as exc:
                    db.session.rollback()
                    flash(str(exc), "error")
                except Exception:
                    db.session.rollback()
                    raise
    return render_template("pages/importer.html", summary=summary, active_page="import", nav_items=_nav_items())


@importer_bp.post("/import/sales")
def import_sales_csv():
    """Add historical sales from a CSV without touching stock or the catalog."""
    denied = _guard()
    if denied:
        return denied
    user_data = session.get("user") or {}
    owner = db.session.get(User, user_data.get("id")) if user_data.get("id") else None
    if owner is None:
        flash("Importing sales requires a signed-in owner account.", "error")
        return redirect(url_for("importer.index"))
    upload = request.files.get("file")
    if not upload or not upload.filename:
        flash("Choose a sales CSV file to import.", "error")
        return redirect(url_for("importer.index"))
    if not upload.filename.lower().endswith(".csv"):
        flash("Sales imports must be a .csv file.", "error")
        return redirect(url_for("importer.index"))
    content = upload.read(MAX_IMPORT_BYTES + 1)
    if len(content) > MAX_IMPORT_BYTES:
        flash("File is too large. Maximum size is 10 MB.", "error")
        return redirect(url_for("importer.index"))
    try:
        result = import_sales(db.session, parse_sales_csv(content), owner)
    except SalesImportError as exc:
        db.session.rollback()
        flash(str(exc), "error")
        return redirect(url_for("importer.index"))
    message = f"Imported {result['receipts']} receipts ({result['lines']} sale lines). Stock was not changed."
    if result["skipped"]:
        message += f" Skipped {result['skipped']} receipts that were already imported."
    flash(message, "success")
    return redirect(url_for("importer.index"))


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
