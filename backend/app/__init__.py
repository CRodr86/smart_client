"""
Application factory.
"""

import os
import logging
from flask import Flask
from app.config import config_by_name
from app.extensions import db, jwt, migrate, cors
from app.routes import auth_bp, wallet_bp, payin_bp, payout_bp, webhook_bp


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the Flask application."""
    if config_name is None:
        config_name = os.getenv("FLASK_ENV", "development")

    app = Flask(__name__)
    app.config.from_object(config_by_name[config_name])
    
    # Logging: INFO in development, WARNING in production
    log_level = logging.INFO if config_name == "development" else logging.WARNING
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )

    # Initialize extensions
    db.init_app(app)
    jwt.init_app(app)
    migrate.init_app(app, db)
    cors.init_app(app, resources={r"/api/*": {"origins": "*"}})

    # Register blueprints
    app.register_blueprint(auth_bp)
    app.register_blueprint(wallet_bp)
    app.register_blueprint(payin_bp)
    app.register_blueprint(payout_bp)
    app.register_blueprint(webhook_bp)

    @app.get("/health")
    def health():
        return {"status": "ok"}, 200

    return app
