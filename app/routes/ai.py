"""Owner-only Gemini assistant and business projections."""
from flask import Blueprint, jsonify, redirect, render_template, request, session, url_for
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.services.ai_service import TOPICS, chat, projection

ai_bp = Blueprint("ai", __name__)


def _owner_required():
    user = session.get("user")
    if not user:
        return redirect(url_for("web.login"))
    if user.get("role") != "owner":
        return redirect(url_for("web.index"))
    return None


@ai_bp.get("/ask")
def ask_page():
    denied = _owner_required()
    if denied:
        return denied
    return render_template("pages/ask.html", active_page="ask", nav_items=_nav_items())


@ai_bp.get("/projections")
def projections_page():
    denied = _owner_required()
    if denied:
        return denied
    return render_template("pages/projections.html", topics=TOPICS, active_page="projections", nav_items=_nav_items())


@ai_bp.post("/api/ai/chat")
def chat_api():
    user = session.get("user")
    if not user:
        return jsonify({"error": "Sign in to use ShopScope AI."}), 401
    if user.get("role") != "owner":
        return jsonify({"error": "Owner access required."}), 403
    payload = request.get_json(silent=True) or {}
    message = payload.get("message")
    history = payload.get("history", [])
    if not isinstance(message, str) or not message.strip() or len(message) > 6000:
        return jsonify({"error": "Message must contain 1 to 6000 characters."}), 400
    if not isinstance(history, list):
        return jsonify({"error": "History must be a list."}), 400
    safe_history = []
    for item in history[-20:]:
        if isinstance(item, dict) and item.get("role") in ("user", "assistant") and isinstance(item.get("text"), str):
            safe_history.append({"role": item["role"], "text": item["text"][:6000]})
    try:
        result = chat(db, message.strip(), safe_history)
        return jsonify(result)
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception:
        db.session.rollback()
        return jsonify({"error": "AI response failed. Check Gemini configuration and API availability."}), 502


@ai_bp.post("/api/ai/projections/<topic_id>")
def projection_api(topic_id):
    user = session.get("user")
    if not user:
        return jsonify({"error": "Sign in to use ShopScope AI."}), 401
    if user.get("role") != "owner":
        return jsonify({"error": "Owner access required."}), 403
    if topic_id not in TOPICS:
        return jsonify({"error": "Unknown projection topic."}), 404
    try:
        return jsonify(projection(db, topic_id))
    except RuntimeError as exc:
        return jsonify({"error": str(exc)}), 503
    except Exception:
        db.session.rollback()
        return jsonify({"error": "Projection generation failed. Check Gemini configuration and API availability."}), 502


def _nav_items():
    from app.routes.web import NAV_ITEMS
    return NAV_ITEMS
