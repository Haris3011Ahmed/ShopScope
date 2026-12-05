"""POS and receipt pages. Attribution: Haris's sales-operations workstream."""
import json
from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from sqlalchemy import select

from app.extensions import db
from app.models import Product, User
from app.services.inventory_service import list_products
from app.services.sales_service import SaleValidationError, create_sale, get_sale, to_receipt
from app.services.stock_service import InsufficientStockError, ProductNotFoundError

sales_bp = Blueprint("sales", __name__)


def _guard(roles=("owner", "cashier")):
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") not in roles:
        return redirect(url_for("web.index"))
    return None


@sales_bp.route("/pos", methods=["GET", "POST"])
def pos():
    denied = _guard()
    if denied:
        return denied
    if request.method == "POST":
        user_data = session.get("user") or {}
        cashier = db.session.get(User, user_data.get("id")) if user_data.get("id") else None
        if cashier is None:
            flash("Checkout requires a signed-in staff account. Demo sessions cannot write transactions.", "error")
            return redirect(url_for("sales.pos"))
        try:
            items = json.loads(request.form.get("items_json", "[]"))
            if not isinstance(items, list):
                raise ValueError
            payment_method = request.form.get("payment_method", "cash")
            if payment_method not in ("cash", "card"):
                raise ValueError
            customer_name = request.form.get("customer_name", "").strip() or None
            if customer_name and len(customer_name) > 200:
                raise ValueError
            receipt = create_sale(db.session, cashier, {
                "items": items,
                "payment_method": payment_method,
                "customer_name": customer_name,
            })
            flash("Sale complete.", "success")
            return redirect(url_for("sales.receipt", sale_id=receipt["id"]))
        except (ValueError, TypeError, json.JSONDecodeError):
            db.session.rollback()
            flash("Your cart or checkout details are invalid. Please review the sale.", "error")
        except InsufficientStockError as exc:
            db.session.rollback()
            flash(f"Not enough stock for product #{exc.product_id}. Available: {exc.available}.", "error")
        except ProductNotFoundError as exc:
            db.session.rollback()
            flash(f"Product #{exc.product_id} could not be found.", "error")
        except SaleValidationError as exc:
            db.session.rollback()
            flash(str(exc), "error")

    products = list_products(db.session)
    avg_price = sum(p.sell_price for p in products) / len(products) if products else 0
    return render_template("pages/pos.html", products=products, avg_price=avg_price,
                           active_page="pos", nav_items=_nav_items())


@sales_bp.get("/sales/<int:sale_id>")
def receipt(sale_id):
    denied = _guard()
    if denied:
        return denied
    sale = get_sale(db.session, sale_id)
    if sale is None:
        flash("Receipt not found.", "error")
        return redirect(url_for("sales.pos"))
    return render_template("pages/receipt.html", sale=to_receipt(sale),
                           active_page="pos", nav_items=_nav_items())


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS


# Customer returns: Haris sales-operations workstream.
from app.services.returns_service import (
    ReturnValidationError, create_return, list_returns,
)

returns_bp = Blueprint("returns", __name__)


def _returns_guard():
    return _guard(("owner", "cashier"))


@returns_bp.route("/returns", methods=["GET", "POST"])
def index():
    denied = _returns_guard()
    if denied:
        return denied
    sale = None
    lookup_error = None
    sale_id = request.values.get("sale_id", "").strip()
    if request.method == "POST" and request.form.get("action") == "lookup":
        if sale_id.isdigit():
            sale_obj = get_sale(db.session, int(sale_id))
            if sale_obj is not None:
                sale = to_receipt(sale_obj)
                returned_by_product = {}
                for ret in list_returns(db.session, sale_id=sale_obj.id):
                    for item in ret["items"]:
                        returned_by_product[item["product_id"]] = returned_by_product.get(item["product_id"], 0) + item["quantity"]
                for item in sale["items"]:
                    item["returned_quantity"] = returned_by_product.get(item["product_id"], 0)
                    item["returnable_quantity"] = max(0, item["quantity"] - item["returned_quantity"])
            else:
                lookup_error = "Sale not found."
        else:
            lookup_error = "Enter a valid sale or receipt ID."
    elif request.method == "POST" and request.form.get("action") == "return":
        user_data = session.get("user") or {}
        user = db.session.get(User, user_data.get("id")) if user_data.get("id") else None
        if user is None:
            flash("Processing a return requires a signed-in staff account.", "error")
            return redirect(url_for("returns.index"))
        try:
            items = []
            for key, value in request.form.items():
                if key.startswith("qty_") and value.strip():
                    quantity = int(value)
                    if quantity > 0:
                        items.append({"product_id": int(key[4:]), "quantity": quantity})
            create_return(db.session, user, {
                "sale_id": int(request.form.get("sale_id", "0")),
                "items": items,
                "reason": request.form.get("reason", "").strip() or None,
            })
            flash("Return processed and stock restored.", "success")
            return redirect(url_for("returns.index", sale_id=request.form.get("sale_id")))
        except (ValueError, TypeError, ReturnValidationError, LookupError) as exc:
            db.session.rollback()
            flash(str(exc) or "Could not process this return.", "error")
            return redirect(url_for("returns.index", sale_id=request.form.get("sale_id")))

    # GET after redirect can show the referenced sale for convenience.
    if request.method == "GET" and sale_id.isdigit():
        sale_obj = get_sale(db.session, int(sale_id))
        if sale_obj is not None:
            sale = to_receipt(sale_obj)
            returned_by_product = {}
            for ret in list_returns(db.session, sale_id=sale_obj.id):
                for item in ret["items"]:
                    returned_by_product[item["product_id"]] = returned_by_product.get(item["product_id"], 0) + item["quantity"]
            for item in sale["items"]:
                item["returned_quantity"] = returned_by_product.get(item["product_id"], 0)
                item["returnable_quantity"] = max(0, item["quantity"] - item["returned_quantity"])
        else:
            lookup_error = "Sale not found."
    return render_template("pages/returns.html", sale=sale, sale_id=sale_id,
                           lookup_error=lookup_error, active_page="returns", nav_items=_nav_items())
