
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

    # Carrega as variáveis do .env local.
    # No Render, as variáveis serão configuradas no painel.
    load_dotenv(os.path.join(raiz, ".env"))

    pasta_instance = os.path.join(raiz, "instance")
    pasta_uploads = os.path.join(
        raiz, "static", "uploads"
    )

    # Permite alterar os caminhos na hospedagem
    # sem modificar novamente o código.
    database_path = os.getenv(
        "DATABASE_PATH",
        os.path.join(pasta_instance, "guardiao.db")
    )

    upload_folder = os.getenv(
        "UPLOAD_FOLDER",
        pasta_uploads
    )

    os.makedirs(os.path.dirname(database_path), exist_ok=True)
    os.makedirs(upload_folder, exist_ok=True)

    app = Flask(
        __name__,
        template_folder="../templates",
        static_folder="../static"
    )

    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY")

    if not app.config["SECRET_KEY"]:
        raise RuntimeError(
            "Configure SECRET_KEY nas variáveis de ambiente."
        )

    app.config["DATABASE"] = database_path
    app.config["UPLOAD_FOLDER"] = upload_folder

    app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

    app.config["PERMANENT_SESSION_LIFETIME"] = timedelta(
        hours=8
    )

    app.config["SESSION_COOKIE_HTTPONLY"] = True
    app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

    if os.getenv("RENDER"):
        app.config["SESSION_COOKIE_SECURE"] = True

    csrf.init_app(app)

    from app.routes import main

    app.register_blueprint(main)

    app.teardown_appcontext(close_db)

    with app.app_context():
        init_db()

    return app
