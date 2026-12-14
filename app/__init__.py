
import os

from datetime import timedelta
from flask import Flask
from dotenv import load_dotenv
from flask_wtf.csrf import CSRFProtect

from app.db import init_db, close_db


csrf = CSRFProtect()


def create_app():
    raiz = os.path.abspath(
        os.path.join(os.path.dirname(__file__), "..")
    )

    load_dotenv(os.path.join(raiz, ".env"))

    pasta_instance = os.path.join(raiz, "instance")
    pasta_uploads = os.path.join(raiz, "static", "uploads")

    os.makedirs(pasta_instance, exist_ok=True)
    os.makedirs(pasta_uploads, exist_ok=True)

    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static"
    )

    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    if not app.config["SECRET_KEY"]:
        raise RuntimeError(
            "Configure SECRET_KEY no arquivo .env"
        )

    app.config["DATABASE"] = os.path.join(
        pasta_instance,
        "guardiao.db"
    )

    app.config["UPLOAD_FOLDER"] = pasta_uploads
    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(hours=8)

    csrf.init_app(app)

    from app.routes import main

    app.register_blueprint(main)

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    return app
