from __future__ import annotations

from pathlib import Path

from flask import Flask, has_request_context
from werkzeug.middleware.proxy_fix import ProxyFix

from app.config import Config
from app.extensions import db


def create_app(config_object: type[Config] = Config) -> Flask:
    app = Flask(
        __name__,
        instance_relative_config=True,
        template_folder="../templates",
        static_folder="../static",
    )
    app.config.from_object(config_object)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)  # type: ignore[assignment]

    Path(app.instance_path).mkdir(parents=True, exist_ok=True)
    Path(app.config["REPORTS_DIR"]).mkdir(parents=True, exist_ok=True)

    db.init_app(app)

    from app.models import User
    from app.services.auth import current_user_id

    @app.context_processor
    def inject_globals() -> dict[str, object]:
        user_id = current_user_id() if has_request_context() else None
        current_user = db.session.get(User, user_id) if user_id else None
        return {
            "current_user": current_user,
            "app_title": app.config["APP_TITLE"],
            "disclaimer": app.config["DISCLAIMER"],
        }

    from app.routes.auth import bp as auth_bp
    from app.routes.pages import bp as pages_bp
    from app.api.centers import bp as centers_bp
    from app.api.scheduler import bp as scheduler_bp
    from app.api.trigger import bp as trigger_bp

    app.register_blueprint(auth_bp)
    app.register_blueprint(pages_bp)
    app.register_blueprint(centers_bp)
    app.register_blueprint(trigger_bp)
    app.register_blueprint(scheduler_bp)

    from app.services.scheduler_service import init_scheduler

    init_scheduler(app)
    return app
