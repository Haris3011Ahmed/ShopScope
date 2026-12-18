"""ShopScope Flask application factory."""
from flask import Flask
from dotenv import load_dotenv
load_dotenv()
import os
import secrets

from config import DEV_SECRET_KEY, Config


def create_app(config_object=Config):
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(config_object)
    app.config.setdefault("BUSINESS_TIMEZONE", "Asia/Karachi")
    app.config.setdefault("CRON_SECRET", "")
    app.config.setdefault("DEMO_STORE_CODE", "")
    _require_real_secret_key(app)
    _require_database_on_vercel(app)

    from app.extensions import csrf, db, migrate
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    # Import all tables so Alembic sees the complete consolidated metadata.
    from app import models  # noqa: F401
    from app import tenancy  # noqa: F401  (registers the per-store query filter)

    from app.routes.web import web_bp
    from app.routes.inventory import inventory_bp
    from app.routes.purchases import purchases_bp
    from app.routes.sales import sales_bp, returns_bp
    from app.routes.operations import ops_bp
    from app.routes.importer import importer_bp
    from app.routes.ai import ai_bp
    from app.routes.cron import cron_bp
    from app.routes.stock import stock_bp
    from app.routes.partners import partners_bp
    from app.routes.register import register_bp
    app.register_blueprint(web_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(purchases_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(returns_bp)
    app.register_blueprint(ops_bp)
    app.register_blueprint(importer_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(cron_bp)
    app.register_blueprint(stock_bp)
    app.register_blueprint(partners_bp)
    app.register_blueprint(register_bp)

    from app.cli import register_cli
    register_cli(app)

    @app.template_filter("local")
    def local_time(value):
        """Show a stored (UTC) timestamp in the signed-in store's time zone."""
        from datetime import UTC, datetime
        from zoneinfo import ZoneInfo
        from flask import g
        if not isinstance(value, datetime):
            return value
        store = g.get("store")
        if value.tzinfo is None:
            value = value.replace(tzinfo=UTC)
        try:
            return value.astimezone(ZoneInfo(store["timezone"])) if store else value
        except (KeyError, ValueError):
            return value

    @app.context_processor
    def inject_shell_state():
        from flask import g, session
        from app.services.store_service import currency_symbol
        def category_colors(name):
            palette = [("#e0923e", "#c2603a"), ("#3f8f5c", "#2f6b46"),
                       ("#7c5cff", "#c2437a"), ("#3b82f6", "#06b6d4"),
                       ("#d4a853", "#b8863a"), ("#e05c7a", "#a33e5c")]
            value = 0
            for char in name:
                value = (value * 31 + ord(char)) & 0xFFFFFFFF
            return palette[value % len(palette)]
        from app.routes.web import NAV_ITEMS, nav_sections_for
        store = g.get("store")
        return {"current_user": session.get("user"), "nav_sections_for": nav_sections_for, "nav_items": NAV_ITEMS,
                "category_colors": category_colors, "current_store": store,
                "currency": currency_symbol(store["currency"]) if store else "Rs"}

    return app


def _require_real_secret_key(app):
    """Never serve a deployment whose session cookies could be forged.

    The fallback key is public in this repository, so anyone could sign an
    owner session with it. Vercel sets VERCEL_ENV on deployed functions:
    production must have a real SECRET_KEY, while previews without one get a
    random per-instance key so they still boot (sessions may reset between
    instances there).
    """
    vercel_env = os.getenv("VERCEL_ENV")
    if app.testing or not vercel_env:
        return
    key = app.config.get("SECRET_KEY") or ""
    if key and key != DEV_SECRET_KEY:
        return
    if vercel_env == "production":
        raise RuntimeError(
            "SECRET_KEY is not set. Add a long random SECRET_KEY to the Vercel "
            "project's Production environment variables."
        )
    app.logger.warning("SECRET_KEY is not set for this %s deployment; using a random key.", vercel_env)
    app.config["SECRET_KEY"] = secrets.token_hex(32)


def _require_database_on_vercel(app):
    """Fail with a clear message instead of a read-only filesystem error.

    Without DATABASE_URL the app falls back to a local SQLite file, and
    Flask-SQLAlchemy then tries to create an instance folder, which crashes on
    Vercel's read-only filesystem with an unhelpful OSError.
    """
    if app.testing or not os.getenv("VERCEL_ENV"):
        return
    if str(app.config.get("SQLALCHEMY_DATABASE_URI", "")).startswith("sqlite"):
        raise RuntimeError(
            f"DATABASE_URL is not set for this {os.getenv('VERCEL_ENV')} deployment. "
            "Add it in the Vercel project's environment variables for this environment."
        )
