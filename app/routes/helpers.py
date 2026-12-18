"""Small helpers shared by the page blueprints."""
from __future__ import annotations

import csv
import io
from datetime import date

from flask import Response, g, redirect, session, url_for

from app.extensions import db
from app.models import Business, User


def guard(*roles):
    """Redirect away unless someone with one of `roles` is signed in. Returns None when allowed."""
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") not in roles:
        return redirect(url_for("web.index"))
    return None


def acting_user() -> User | None:
    """The signed-in staff account (None for the read-only guest demo)."""
    data = session.get("user") or {}
    return db.session.get(User, data["id"]) if data.get("id") else None


def store() -> Business | None:
    data = session.get("user") or {}
    return db.session.get(Business, data.get("business_id")) if data.get("business_id") else None


def lead_time_days() -> int:
    current = store()
    return int(current.lead_time_days or 7) if current is not None else 7


def int_arg(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def date_arg(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def csv_response(filename: str, header: list[str], rows) -> Response:
    """A CSV download. Cells starting with = + - @ are prefixed so spreadsheets never run them as formulas."""
    buffer = io.StringIO()
    writer = csv.writer(buffer)
    writer.writerow(header)
    for row in rows:
        writer.writerow([("'" + c) if isinstance(c, str) and c[:1] in ("=", "+", "-", "@") else c for c in row])
    code = (g.get("store") or {}).get("code", "")
    name = f"shopscope-{code.lower()}-{filename}" if code else f"shopscope-{filename}"
    return Response("\ufeff" + buffer.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="{name}"'})
