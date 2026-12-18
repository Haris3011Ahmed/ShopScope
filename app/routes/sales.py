"""POS, receipts, sales history and returns. Attribution: Haris's sales-operations workstream."""
import json

from flask import Blueprint, flash, jsonify, redirect, render_template, request, url_for

from app.extensions import db
from app.models import User
from app.routes.helpers import acting_user, csv_response, date_arg, guard, int_arg, store
from app.services import engine
from app.services.inventory_service import list_categories, list_products
from app.services.returns_service import ReturnValidationError, create_return, list_returns
from app.services.sales_service import (
    PAYMENT_METHODS,
    SaleValidationError,
    create_sale,
    get_sale,
    list_sales,
    open_shift,
    quote,
    to_receipt,
)
from app.services.stock_service import InsufficientStockError, ProductNotFoundError
from app.services.store_service import store_timezone

sales_bp = Blueprint("sales", __name__)
ROLES = ("owner", "cashier")


def _checkout_values(form):
    items = json.loads(form.get("items_json", "[]"))
    if not isinstance(items, list) or not all(isinstance(i, dict) for i in items):
        raise ValueError
    customer_name = form.get("customer_name", "").strip() or None
    if customer_name and len(customer_name) > 200:
        raise ValueError
    note = form.get("note", "").strip() or None
    if note and len(note) > 300:
        raise SaleValidationError("Sale notes must be 300 characters or fewer.")
    return {
        "items": items,
        "payment_method": form.get("payment_method", "cash"),
        "customer_id": int_arg(form.get("customer_id")),
        "customer_name": customer_name,
        "note": note,
        "discount_kind": form.get("discount_kind") or "none",
        "discount_value": form.get("discount_value") or 0,
        "tendered": form.get("tendered") or None,
    }


@sales_bp.route("/pos", methods=["GET", "POST"])
def pos():
    denied = guard(*ROLES)
    if denied:
        return denied
    if request.method == "POST":
        cashier = acting_user()
        if cashier is None:
            flash("Checkout requires a signed-in staff account. Demo sessions cannot write transactions.", "error")
            return redirect(url_for("sales.pos"))
        try:
            receipt = create_sale(db.session, cashier, _checkout_values(request.form))
            flash("Sale complete." + (f" Change due: {receipt['change']:,.2f}." if receipt.get("change") else ""), "success")
            return redirect(url_for("sales.receipt", sale_id=receipt["id"], new=1))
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
        except engine.EngineUnavailableError as exc:
            db.session.rollback()
            flash(f"The till could not price this sale: {exc}", "error")

    products = list_products(db.session)
    current = store()
    shift = open_shift(db.session)
    return render_template("pages/pos.html", products=products, categories=list_categories(db.session),
                           payment_methods=PAYMENT_METHODS, shift=shift,
                           prices_include_tax=bool(current.prices_include_tax) if current else True,
                           active_page="pos")


@sales_bp.post("/api/pos/quote")
def pos_quote():
    """Price a cart with the engine without selling it (the till shows these totals before payment)."""
    denied = guard(*ROLES)
    if denied:
        return jsonify({"error": "Sign in first."}), 401
    from app.models import Product
    payload = request.get_json(silent=True) or {}
    lines = []
    for item in payload.get("items", [])[:500]:
        product = db.session.get(Product, int_arg(item.get("product_id"), 0))
        quantity = int_arg(item.get("quantity"), 0)
        if product is None or not product.is_active or quantity < 1:
            continue
        lines.append({"product_id": product.id, "quantity": quantity, "unit_price": product.sell_price,
                      "discount_percent": item.get("discount_percent") or 0, "tax_rate": product.tax_rate or 0})
    if not lines:
        return jsonify({"lines": [], "total": None})
    current = store()
    try:
        result = quote(lines, prices_include_tax=bool(current.prices_include_tax) if current else True,
                       discount_kind=payload.get("discount_kind") or "none",
                       discount_value=float(payload.get("discount_value") or 0),
                       payment_method=payload.get("payment_method") or "cash",
                       tendered=float(payload["tendered"]) if payload.get("tendered") not in (None, "") else None)
    except (SaleValidationError, ValueError) as exc:
        return jsonify({"error": str(exc) or "Check the discount and payment."}), 400
    except engine.EngineUnavailableError as exc:
        return jsonify({"error": str(exc)}), 503
    return jsonify(result)


@sales_bp.get("/sales/<int:sale_id>")
def receipt(sale_id):
    denied = guard(*ROLES)
    if denied:
        return denied
    sale = get_sale(db.session, sale_id)
    if sale is None:
        flash("Receipt not found.", "error")
        return redirect(url_for("sales.history"))
    returns = list_returns(db.session, sale_id=sale_id)
    return render_template("pages/receipt.html", sale=to_receipt(sale), returns=returns, store=store(),
                           just_sold=request.args.get("new") == "1", active_page="pos" if request.args.get("new") else "sales")


@sales_bp.get("/sales")
def history():
    denied = guard(*ROLES)
    if denied:
        return denied
    tz = store_timezone()
    date_from, date_to = date_arg(request.args.get("date_from")), date_arg(request.args.get("date_to"))
    cashier_id = int_arg(request.args.get("cashier_id"))
    method = request.args.get("payment_method") or None
    search = request.args.get("search", "").strip() or None
    sales = list_sales(db.session, date_from, date_to, tz_name=tz, cashier_id=cashier_id,
                       payment_method=method if method in PAYMENT_METHODS else None, search=search,
                       limit=5000 if request.args.get("format") == "csv" else 300)
    if request.args.get("format") == "csv":
        return csv_response("sales.csv", ["receipt", "date", "cashier", "customer", "payment", "items", "subtotal",
                                          "discount", "tax", "total"],
                            [[s["id"], s["created_at"].isoformat(), s["cashier_name"], s["customer_name"] or "",
                              s["payment_label"], sum(i["quantity"] for i in s["items"]), s["gross"], s["discount"],
                              s["tax"], s["total_amount"]] for s in sales])
    from sqlalchemy import select
    staff = list(db.session.execute(select(User).where(User.role.in_(("owner", "cashier"))).order_by(User.full_name)).scalars())
    totals = {"count": len(sales), "amount": round(sum(s["total_amount"] for s in sales), 2),
              "discount": round(sum(s["discount"] for s in sales), 2),
              "items": sum(i["quantity"] for s in sales for i in s["items"])}
    return render_template("pages/sales.html", sales=sales, totals=totals, staff=staff, payment_methods=PAYMENT_METHODS,
                           filters=request.args, active_page="sales")


# Customer returns: Haris sales-operations workstream.
returns_bp = Blueprint("returns", __name__)


def _returnable(sale_obj):
    sale = to_receipt(sale_obj)
    returned_by_product = {}
    for ret in list_returns(db.session, sale_id=sale_obj.id):
        for item in ret["items"]:
            returned_by_product[item["product_id"]] = returned_by_product.get(item["product_id"], 0) + item["quantity"]
    for item in sale["items"]:
        item["returned_quantity"] = returned_by_product.get(item["product_id"], 0)
        item["returnable_quantity"] = max(0, item["quantity"] - item["returned_quantity"])
        item["unit_refund"] = round(item["subtotal"] / item["quantity"], 2) if item["quantity"] else 0
    return sale


@returns_bp.route("/returns", methods=["GET", "POST"])
def index():
    denied = guard(*ROLES)
    if denied:
        return denied
    sale = None
    lookup_error = None
    sale_id = request.values.get("sale_id", "").strip().lstrip("#")
    if request.method == "POST" and request.form.get("action") == "return":
        user = acting_user()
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
            result = create_return(db.session, user, {
                "sale_id": int(request.form.get("sale_id", "0")),
                "items": items,
                "reason": request.form.get("reason", "").strip()[:500] or None,
                "refund_method": request.form.get("refund_method") or "cash",
            })
            flash(f"Return processed and stock restored. Refund {result['refund_amount']:,.2f} "
                  f"by {PAYMENT_METHODS.get(result['refund_method'], result['refund_method']).lower()}.", "success")
            return redirect(url_for("returns.index", sale_id=request.form.get("sale_id")))
        except (ValueError, TypeError, ReturnValidationError, LookupError) as exc:
            db.session.rollback()
            flash(str(exc) or "Could not process this return.", "error")
            return redirect(url_for("returns.index", sale_id=request.form.get("sale_id")))

    if sale_id:
        if sale_id.isdigit():
            sale_obj = get_sale(db.session, int(sale_id))
            if sale_obj is not None:
                sale = _returnable(sale_obj)
            else:
                lookup_error = "Sale not found."
        else:
            lookup_error = "Enter a valid sale or receipt number."
    recent = list_returns(db.session, limit=15)
    return render_template("pages/returns.html", sale=sale, sale_id=sale_id, lookup_error=lookup_error,
                           recent=recent, payment_methods=PAYMENT_METHODS, active_page="returns")
