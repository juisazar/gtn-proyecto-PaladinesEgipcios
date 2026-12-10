import logging
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, redirect, request, url_for

from auth import bp as auth_bp
from availability import bp as availability_bp
from db import close_db, get_db
from errors import register_error_handlers
from notifications import bp as notifications_bp
from reservations import bp as reservations_bp
from rooms import bp as rooms_bp

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)


def create_app():
    app = Flask(__name__)
    secret_key = os.getenv("SECRET_KEY", "").strip()
    if not secret_key:
        raise RuntimeError("SECRET_KEY es obligatorio")
    app.config.update(
        SECRET_KEY=secret_key,
        MAX_CONTENT_LENGTH=1024 * 1024,
        DATABASE_URL=os.getenv(
            "DATABASE_URL",
            "postgresql://gtn:gtn@localhost:5432/gtn",
        ),
        APP_TIMEZONE=os.getenv("APP_TIMEZONE", "America/Bogota"),
        LAST_MINUTE_HOURS=int(os.getenv("LAST_MINUTE_HOURS", "24")),
        CANCEL_DEADLINE_HOURS=int(os.getenv("CANCEL_DEADLINE_HOURS", "2")),
        DEFAULT_SLOT_MINUTES=int(os.getenv("DEFAULT_SLOT_MINUTES", "120")),
        DEFAULT_MAX_HOURS=int(os.getenv("DEFAULT_MAX_HOURS", "4")),
        AWS_REGION=os.getenv("AWS_REGION", "us-east-1"),
        SNS_TOPIC_ARN=os.getenv("SNS_TOPIC_ARN", ""),
        ALERT_EMAIL=os.getenv("ALERT_EMAIL", ""),
        SESSION_COOKIE_HTTPONLY=True,
        SESSION_COOKIE_SAMESITE="Lax",
        SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "0") == "1",
    )

    app.register_blueprint(auth_bp)
    app.register_blueprint(rooms_bp)
    app.register_blueprint(availability_bp)
    app.register_blueprint(notifications_bp)
    app.register_blueprint(reservations_bp)
    app.teardown_appcontext(close_db)
    register_error_handlers(app)

    @app.after_request
    def security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault(
            "Referrer-Policy", "strict-origin-when-cross-origin"
        )
        response.headers.setdefault(
            "Permissions-Policy",
            "camera=(), microphone=(), geolocation=()",
        )
        response.headers.setdefault(
            "Content-Security-Policy",
            "default-src 'self'; img-src 'self' data:; "
            "style-src 'self' 'unsafe-inline'; script-src 'self'; "
            "connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'self'; form-action 'self'",
        )
        if request.is_secure:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    @app.get("/")
    def index():
        """Prototipo de la interfaz (entregable #6)."""
        return redirect(url_for("static", filename="index.html"))

    @app.get("/health")
    def health():
        return jsonify(
            status="ok",
            service="gtn-reservas",
            version="1.1",
        )

    @app.get("/ready")
    def ready():
        try:
            conn = get_db()
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
        except Exception:
            app.logger.exception("Database readiness check failed")
            return jsonify(status="not_ready", database="error"), 503

        return jsonify(status="ready", database="ok")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("APP_PORT", os.getenv("PORT", "8000"))),
    )
