"""ShopScope Flask application factory."""
from flask import Flask
from dotenv import load_dotenv
load_dotenv()
import os

from config import DEV_SECRET_KEY, Config


def create_app(config_object=Config):
    app = Flask(__name__, static_folder="static", template_folder="templates")
    app.config.from_object(config_object)
    _require_real_secret_key(app)

    from app.extensions import csrf, db, migrate
    db.init_app(app)
    migrate.init_app(app, db)
    csrf.init_app(app)
    # Import all tables so Alembic sees the complete consolidated metadata.
    from app import models  # noqa: F401

    from app.routes.web import web_bp
    from app.routes.inventory import inventory_bp
    from app.routes.purchases import purchases_bp
    from app.routes.sales import sales_bp, returns_bp
    from app.routes.operations import ops_bp
    from app.routes.importer import importer_bp
    from app.routes.ai import ai_bp
    from app.routes.market_basket import basket_bp
    app.register_blueprint(web_bp)
    app.register_blueprint(inventory_bp)
    app.register_blueprint(purchases_bp)
    app.register_blueprint(sales_bp)
    app.register_blueprint(returns_bp)
    app.register_blueprint(ops_bp)
    app.register_blueprint(importer_bp)
    app.register_blueprint(ai_bp)
    app.register_blueprint(basket_bp)

    @app.context_processor
    def inject_shell_state():
        from flask import session
        def category_colors(name):
            palette = [("#e0923e", "#c2603a"), ("#3f8f5c", "#2f6b46"),
                       ("#7c5cff", "#c2437a"), ("#3b82f6", "#06b6d4"),
                       ("#d4a853", "#b8863a"), ("#e05c7a", "#a33e5c")]
            value = 0
            for char in name:
                value = (value * 31 + ord(char)) & 0xFFFFFFFF
            return palette[value % len(palette)]
        return {"current_user": session.get("user"), "appearance": session.get("appearance", {}),
                "category_colors": category_colors}

    return app


def _require_real_secret_key(app):
    """Refuse to serve a deployment whose session cookies could be forged.

    The fallback key is public in this repository, so anyone could sign an
    owner session with it. Vercel sets VERCEL=1 for every deployed function.
    """
    if app.testing or not os.getenv("VERCEL"):
        return
    key = app.config.get("SECRET_KEY") or ""
    if key == DEV_SECRET_KEY or len(key) < 32:
        raise RuntimeError(
            "SECRET_KEY is missing or too short. Set a random value of at least "
            "32 characters in the Vercel project's environment variables."
        )
