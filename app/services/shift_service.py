"""Till shifts: open with a float, pay cash in or out, close with a count.

The X report (during a shift) and Z report (at close) are worked out by the
C++ engine's shift module from the shift's sales, refunds and cash movements.
"""
from __future__ import annotations

from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import func, select

from app.models import CashMovement, Return, Sale, SaleItem, Shift, User
from app.services import engine
from app.services.sales_service import PAYMENT_METHODS, open_shift


class ShiftError(ValueError):
    pass


def _money(raw, label, *, allow_zero=True) -> float:
    try:
        value = round(float(raw), 2)
    except (TypeError, ValueError):
        raise ShiftError(f"Enter the {label} as a number.") from None
    if value < 0 or (value == 0 and not allow_zero) or value > 100_000_000:
        raise ShiftError(f"Enter a valid {label}.")
    return value


def start_shift(db_session, user: User, opening_float) -> Shift:
    if open_shift(db_session) is not None:
        raise ShiftError("A shift is already open. Close it before starting another.")
    shift = Shift(opened_by=user.id, opening_float=_money(opening_float, "opening float"))
    db_session.add(shift)
    db_session.commit()
    return shift


def add_cash_movement(db_session, user: User, shift: Shift, kind: str, amount, reason: str) -> CashMovement:
    if not shift.is_open:
        raise ShiftError("This shift is closed.")
    if kind not in ("in", "out"):
        raise ShiftError("Choose pay in or pay out.")
    reason = (reason or "").strip()
    if not reason or len(reason) > 200:
        raise ShiftError("Give a short reason (up to 200 characters).")
    movement = CashMovement(shift_id=shift.id, kind=kind, amount=_money(amount, "amount", allow_zero=False),
                            reason=reason, created_by=user.id)
    db_session.add(movement)
    db_session.commit()
    return movement


def shift_report(db_session, shift: Shift, tz_name: str, counted: float | None = None) -> dict:
    """X report for an open shift, Z report for a closed one (or when `counted` is given)."""
    tz = ZoneInfo(tz_name)
    if counted is None and shift.counted_cash is not None:
        counted = float(shift.counted_cash)
    lines = [f"shift\t{float(shift.opening_float):.2f}\t{'' if counted is None else f'{counted:.2f}'}"]
    items = dict(db_session.execute(select(SaleItem.sale_id, func.sum(SaleItem.quantity))
                                    .join(Sale, Sale.id == SaleItem.sale_id)
                                    .where(Sale.shift_id == shift.id).group_by(SaleItem.sale_id)).all())
    for sale in db_session.execute(select(Sale).where(Sale.shift_id == shift.id).order_by(Sale.id)).unique().scalars():
        at = sale.created_at if sale.created_at.tzinfo else sale.created_at.replace(tzinfo=UTC)
        local = int(at.astimezone(tz).replace(tzinfo=UTC).timestamp())
        lines.append(f"sale\t{local}\t{sale.payment_method}\t{float(sale.total_amount):.2f}\t"
                     f"{float(sale.discount_amount or 0):.2f}\t{float(sale.tax_amount or 0):.2f}\t{items.get(sale.id, 0)}")
    for method, amount in db_session.execute(select(Return.refund_method, Return.refund_amount)
                                             .where(Return.shift_id == shift.id)):
        lines.append(f"refund\t{method}\t{float(amount):.2f}")
    movements = list(db_session.execute(select(CashMovement).where(CashMovement.shift_id == shift.id)
                                        .order_by(CashMovement.id)).scalars())
    for movement in movements:
        lines.append(f"cash\t{movement.kind}\t{float(movement.amount):.2f}")
    result = engine.run("shift", input_name="shift.tsv", input_bytes=("\n".join(lines) + "\n").encode("utf-8"))
    if result.code != engine.EXIT_OK:
        raise ShiftError("; ".join(result.errors))
    report = {"totals": {}, "methods": [], "hours": [], "movements": movements, "shift": shift,
              "counted": counted is not None}
    for fields in engine.tsv_rows(result.output):
        if fields[0] == "total":
            name, value = fields[1], (fields[2] if len(fields) > 2 else "")
            report["totals"][name] = None if value == "" else (int(value) if name in ("receipts", "items") else float(value))
        elif fields[0] == "method":
            report["methods"].append({"method": PAYMENT_METHODS.get(fields[1], fields[1].title()),
                                      "sales_count": int(fields[2]), "sales": float(fields[3]),
                                      "refund_count": int(fields[4]), "refunds": float(fields[5])})
        elif fields[0] == "hour":
            report["hours"].append({"hour": int(fields[1]), "count": int(fields[2]), "amount": float(fields[3])})
    return report


def close_shift(db_session, user: User, shift: Shift, counted_cash, note: str | None = None) -> dict:
    if not shift.is_open:
        raise ShiftError("This shift is already closed.")
    if note and len(note) > 300:
        raise ShiftError("Notes must be 300 characters or fewer.")
    counted = _money(counted_cash, "counted cash")
    from app.services.store_service import store_timezone
    report = shift_report(db_session, shift, store_timezone(), counted=counted)
    shift.counted_cash = counted
    shift.expected_cash = report["totals"]["expected_cash"]
    shift.closed_at = datetime.now(UTC)
    shift.closed_by = user.id
    shift.note = note or None
    db_session.commit()
    return report


def list_shifts(db_session, limit: int = 30):
    return list(db_session.execute(select(Shift).order_by(Shift.id.desc()).limit(limit)).unique().scalars())
