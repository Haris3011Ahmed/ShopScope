"""Suppliers and customers."""
from __future__ import annotations

import re

from sqlalchemy import func, or_, select
from sqlalchemy.exc import IntegrityError

from app.models import Customer, Product, Purchase, Supplier

_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


class PartnerError(ValueError):
    pass


def _text(form, key, limit, *, required=False, label=None):
    value = (form.get(key) or "").strip()
    if required and not value:
        raise PartnerError(f"{label or key.replace('_', ' ').capitalize()} is required.")
    if len(value) > limit:
        raise PartnerError(f"{label or key.replace('_', ' ').capitalize()} must be at most {limit} characters.")
    return value or None


def _phone(form):
    phone = _text(form, "phone", 30)
    if phone and not all(c.isdigit() or c in "+-() " for c in phone):
        raise PartnerError("Enter a phone number using digits, spaces, +, - or brackets.")
    return phone


def _email(form):
    email = _text(form, "email", 200)
    if email and not _EMAIL.match(email):
        raise PartnerError("Enter a valid email address.")
    return email


def supplier_values(form) -> dict:
    return {"name": _text(form, "name", 200, required=True, label="Supplier name"),
            "contact_name": _text(form, "contact_name", 100, label="Contact name"),
            "phone": _phone(form), "email": _email(form), "notes": _text(form, "notes", 2000)}


def customer_values(form) -> dict:
    return {"name": _text(form, "name", 200, required=True, label="Customer name"),
            "phone": _phone(form), "email": _email(form), "notes": _text(form, "notes", 2000)}


def save_supplier(db_session, values: dict, supplier: Supplier | None = None) -> Supplier:
    clash = db_session.execute(select(Supplier.id).where(func.lower(Supplier.name) == values["name"].lower())).scalar()
    if clash is not None and (supplier is None or clash != supplier.id):
        raise PartnerError("A supplier with that name already exists.")
    if supplier is None:
        supplier = Supplier(**values)
        db_session.add(supplier)
    else:
        for key, value in values.items():
            setattr(supplier, key, value)
    try:
        db_session.commit()
    except IntegrityError:
        db_session.rollback()
        raise PartnerError("A supplier with that name already exists.") from None
    return supplier


def list_suppliers(db_session, include_inactive=False):
    query = select(Supplier).order_by(Supplier.name)
    if not include_inactive:
        query = query.where(Supplier.is_active.is_(True))
    return list(db_session.execute(query).scalars().all())


def supplier_stats(db_session) -> dict[int, dict]:
    """Products and money spent per supplier."""
    products = dict(db_session.execute(select(Product.supplier_id, func.count()).where(Product.is_active.is_(True))
                                       .group_by(Product.supplier_id)).all())
    spend = {sid: (int(n), float(total or 0), last) for sid, n, total, last in db_session.execute(
        select(Purchase.supplier_id, func.count(), func.sum(Purchase.quantity * Purchase.unit_cost),
               func.max(Purchase.created_at)).group_by(Purchase.supplier_id))}
    stats = {}
    for supplier_id in set(products) | set(spend):
        if supplier_id is None:
            continue
        n, total, last = spend.get(supplier_id, (0, 0.0, None))
        stats[supplier_id] = {"products": products.get(supplier_id, 0), "deliveries": n,
                              "spend": round(total, 2), "last_delivery": last}
    return stats


def save_customer(db_session, values: dict, customer: Customer | None = None) -> Customer:
    if customer is None:
        customer = Customer(**values)
        db_session.add(customer)
    else:
        for key, value in values.items():
            setattr(customer, key, value)
    db_session.commit()
    return customer


def list_customers(db_session, search: str | None = None, limit: int | None = None):
    query = select(Customer).order_by(Customer.name, Customer.id)
    if search:
        escaped = search.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        query = query.where(or_(Customer.name.ilike(f"%{escaped}%", escape="\\"),
                                Customer.phone.ilike(f"%{escaped}%", escape="\\"),
                                Customer.email.ilike(f"%{escaped}%", escape="\\")))
    if limit:
        query = query.limit(limit)
    return list(db_session.execute(query).scalars().all())
