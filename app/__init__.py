import os
from pathlib import Path
from dotenv import load_dotenv
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate

load_dotenv()

# Paths
PKG_DIR = Path(__file__).resolve().parent
TEMPLATE_DIR = PKG_DIR / "templates"
STATIC_DIR = PKG_DIR / "static"

UPLOAD_FOLDER = PKG_DIR.parent / "uploads"
UPLOAD_FOLDER.mkdir(exist_ok=True)
EXCEL_MASTER = PKG_DIR.parent / "master_portfolio.xlsx"

db = SQLAlchemy()
migrate = Migrate()


def create_app():
    app = Flask(
        __name__, template_folder=str(TEMPLATE_DIR), static_folder=str(STATIC_DIR)
    )

    # ✅ SECRET KEY for session
    app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "supersecret123")

    app.config["UPLOAD_FOLDER"] = str(UPLOAD_FOLDER)
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv("DATABASE_URL")
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

    db.init_app(app)
    migrate.init_app(app, db)

    with app.app_context():
        db.create_all()

    from .routes import bp

    app.register_blueprint(bp)

    return app
