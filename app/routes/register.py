"""The till's cash register: shifts, cash in and out, X and Z reports."""
from flask import Blueprint, flash, redirect, render_template, request, url_for

from app.extensions import db
from app.models import Shift
from app.routes.helpers import acting_user, guard
from app.services.sales_service import open_shift
from app.services.shift_service import (
    ShiftError,
    add_cash_movement,
    close_shift,
    list_shifts,
    shift_report,
    start_shift,
)
from app.services.store_service import store_timezone

register_bp = Blueprint("register", __name__)
ROLES = ("owner", "cashier")


@register_bp.route("/register", methods=["GET", "POST"])
def index():
    denied = guard(*ROLES)
    if denied:
        return denied
    shift = open_shift(db.session)
    if request.method == "POST":
        user = acting_user()
        if user is None:
            flash("The register needs a signed-in staff account.", "error")
            return redirect(url_for("register.index"))
        action = request.form.get("action")
        try:
            if action == "open":
                start_shift(db.session, user, request.form.get("opening_float", "0"))
                flash("Shift opened. Sales from now on are counted in this shift.", "success")
            elif action in ("in", "out") and shift is not None:
                add_cash_movement(db.session, user, shift, action, request.form.get("amount"), request.form.get("reason", ""))
                flash("Cash " + ("paid in" if action == "in" else "paid out") + " recorded.", "success")
            elif action == "close" and shift is not None:
                report = close_shift(db.session, user, shift, request.form.get("counted_cash"),
                                     request.form.get("note", "").strip() or None)
                variance = report["totals"]["variance"] or 0
                message = "Shift closed. " + ("The drawer balances." if abs(variance) < 0.005 else
                                              f"The drawer is {'over' if variance > 0 else 'short'} by {abs(variance):,.2f}.")
                flash(message, "success" if abs(variance) < 0.005 else "error")
                return redirect(url_for("register.shift_detail", shift_id=shift.id))
            else:
                raise ShiftError("There is no open shift. Open one first.")
        except ShiftError as exc:
            db.session.rollback()
            flash(str(exc), "error")
        return redirect(url_for("register.index"))
    report = shift_report(db.session, shift, store_timezone()) if shift else None
    return render_template("pages/register.html", shift=shift, report=report, shifts=list_shifts(db.session),
                           active_page="register")


@register_bp.get("/register/shifts/<int:shift_id>")
def shift_detail(shift_id):
    denied = guard(*ROLES)
    if denied:
        return denied
    shift = db.session.get(Shift, shift_id)
    if shift is None:
        flash("Shift not found.", "error")
        return redirect(url_for("register.index"))
    return render_template("pages/shift_report.html", shift=shift, report=shift_report(db.session, shift, store_timezone()),
                           active_page="register")
