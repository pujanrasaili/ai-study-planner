from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from database import db
from routes.auth import auth_bp
from routes.subjects import subjects_bp
from routes.schedule import schedule_bp
from routes.progress import progress_bp
from dotenv import load_dotenv
import os
import secrets

load_dotenv()


def create_app(config_overrides=None):
    app = Flask(__name__)

    CORS(app, origins=[
        "http://localhost:5173",
        "https://ai-study-planner-weld.vercel.app"
    ])

    app.config.update(
        SQLALCHEMY_DATABASE_URI=os.getenv(
            "DATABASE_URL", "sqlite:///studyplanner.db"
        ),
        SQLALCHEMY_TRACK_MODIFICATIONS=False,
        JWT_SECRET_KEY=os.getenv("JWT_SECRET_KEY") or secrets.token_hex(32)
    )

    if config_overrides:
        app.config.update(config_overrides)

    db.init_app(app)
    JWTManager(app)

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(subjects_bp, url_prefix="/api/subjects")
    app.register_blueprint(schedule_bp, url_prefix="/api/schedule")
    app.register_blueprint(progress_bp, url_prefix="/api/progress")

    with app.app_context():
        db.create_all()

    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=False)
