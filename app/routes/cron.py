"""Scheduled jobs. Vercel Cron calls these with `Authorization: Bearer <CRON_SECRET>`."""
import hmac

from flask import Blueprint, abort, current_app, jsonify, request

from sqlalchemy.exc import ProgrammingError

from app.extensions import db
from app.services.engine import EngineUnavailableError
from app.services.stock_age_service import run_costing_all_stores

cron_bp = Blueprint("cron", __name__)


def _authorised() -> bool:
    secret = current_app.config.get("CRON_SECRET") or ""
    if not secret:
        return False
    supplied = request.headers.get("Authorization", "")
    return hmac.compare_digest(supplied.encode(), f"Bearer {secret}".encode())


@cron_bp.get("/cron/engine")
def engine_run():
    if not _authorised():
        abort(404)  # do not reveal that the route exists
    try:
        results = run_costing_all_stores(db.session)
    except (EngineUnavailableError, ProgrammingError) as exc:
        db.session.rollback()
        current_app.logger.error("Scheduled engine run failed: %s", exc)
        return jsonify({"ok": False, "error": str(exc)}), 500
    return jsonify({"ok": True, "stores": len(results), "products": sum(results.values())})
