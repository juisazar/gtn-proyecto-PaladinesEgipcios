import logging
import os

import psycopg
from dotenv import load_dotenv
from flask import Flask, jsonify

load_dotenv()

logging.basicConfig(
    level=os.getenv("LOG_LEVEL", "INFO").upper(),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

app = Flask(__name__)

app.config.update(
    SECRET_KEY=os.getenv("SECRET_KEY", "dev-only-change-me"),
    APP_TIMEZONE=os.getenv("APP_TIMEZONE", "America/Bogota"),
    LAST_MINUTE_HOURS=int(os.getenv("LAST_MINUTE_HOURS", "24")),
    CANCEL_DEADLINE_HOURS=int(os.getenv("CANCEL_DEADLINE_HOURS", "2")),
    DEFAULT_SLOT_MINUTES=int(os.getenv("DEFAULT_SLOT_MINUTES", "120")),
    DEFAULT_MAX_HOURS=int(os.getenv("DEFAULT_MAX_HOURS", "4")),
    AWS_REGION=os.getenv("AWS_REGION", "us-east-1"),
    SNS_TOPIC_ARN=os.getenv("SNS_TOPIC_ARN", ""),
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    SESSION_COOKIE_SECURE=os.getenv("SESSION_COOKIE_SECURE", "0") == "1",
)

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "postgresql://gtn:gtn@localhost:5432/gtn",
)


@app.get("/health")
def health():
    return jsonify(
        status="ok",
        service="gtn-reservas",
        version="1.0",
    )


@app.get("/ready")
def ready():
    try:
        with psycopg.connect(DATABASE_URL, connect_timeout=3) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1")
                cur.fetchone()
    except Exception:
        app.logger.exception("Database readiness check failed")
        return jsonify(status="not_ready", database="error"), 503

    return jsonify(status="ready", database="ok")


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=int(os.getenv("PORT", "8000")),
    )