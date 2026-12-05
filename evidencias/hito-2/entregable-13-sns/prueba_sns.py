"""Crea una reserva de última hora y verifica la notificación SNS.

Uso desde app/:
  docker compose run --rm \
    -v "${PWD}/../evidencias/hito-2/entregable-13-sns:/evidence" \
    -v "$HOME/.aws:/home/app/.aws:ro" \
    app python ../evidence/prueba_sns.py

Requiere SNS_TOPIC_ARN y ALERT_EMAIL en app/.env, y credenciales AWS.
"""
import json
import os
import sys
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

sys.path.insert(0, "/app")

from app import app
from db import get_db

TZ = ZoneInfo(os.getenv("APP_TIMEZONE", "America/Bogota"))
OUT = "/evidence/notificacion-sent.json"


def login(client, email, password):
    token = client.get("/api/auth/csrf").get_json()["csrf_token"]
    response = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
        headers={"X-CSRFToken": token},
    )
    if response.status_code != 200:
        raise SystemExit(f"No se pudo iniciar sesión como {email}: {response.get_json()}")
    return response.get_json()["csrf_token"]


def next_start(now):
    start = (now + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
    if start <= now:
        start += timedelta(hours=1)
    if start.hour == 23:
        start = (start + timedelta(days=1)).replace(hour=0)
    return start


def main():
    topic_arn = (os.getenv("SNS_TOPIC_ARN") or "").strip()
    alert_email = (os.getenv("ALERT_EMAIL") or "").strip()
    if not topic_arn:
        raise SystemExit("SNS_TOPIC_ARN está vacío en app/.env")
    if "@" not in alert_email:
        raise SystemExit(
            "ALERT_EMAIL debe ser el correo real suscrito al tema, "
            "sin los signos < >"
        )

    now = datetime.now(TZ)
    start = next_start(now)
    end = start + timedelta(hours=1)
    if end.date() != start.date():
        start = (start + timedelta(days=1)).replace(hour=0)
        end = start + timedelta(hours=1)

    admin = app.test_client()
    admin_token = login(
        admin,
        os.getenv("SEED_ADMIN_EMAIL", "admin@example.com"),
        os.getenv("SEED_ADMIN_PASSWORD", "Admin1234!"),
    )
    docente = app.test_client()
    docente_token = login(
        docente,
        os.getenv("SEED_DOCENTE_EMAIL", "docente@example.com"),
        os.getenv("SEED_DOCENTE_PASSWORD", "Docente1234!"),
    )

    code = f"LAB-SNS-{uuid.uuid4().hex[:6].upper()}"
    room = admin.post(
        "/api/rooms",
        json={
            "code": code,
            "name": "Sala prueba SNS",
            "building": "Bloque SNS",
            "capacity": 15,
            "min_students": 10,
            "opens_at": "00:00",
            "closes_at": "23:59",
            "slot_minutes": 60,
            "max_hours": 4,
            "active": True,
        },
        headers={"X-CSRFToken": admin_token},
    )
    if room.status_code != 201:
        raise SystemExit(f"No se pudo crear la sala: {room.get_json()}")
    room_id = room.get_json()["id"]

    reservation = docente.post(
        "/api/reservations",
        json={
            "room_id": room_id,
            "start": start.isoformat(),
            "end": end.isoformat(),
            "attendees": 12,
            "purpose": "Prueba de alerta SNS",
        },
        headers={"X-CSRFToken": docente_token},
    )
    if reservation.status_code != 201:
        raise SystemExit(f"No se pudo crear la reserva: {reservation.get_json()}")
    reservation_id = reservation.get_json()["id"]

    with app.app_context():
        conn = get_db()
        with conn.cursor() as cur:
            cur.execute(
                """SELECT id, recipient, status, sent_at, detail
                   FROM notifications
                   WHERE reservation_id = %s""",
                (reservation_id,),
            )
            row = cur.fetchone()

    payload = {
        "reservation_id": reservation_id,
        "room_id": room_id,
        "start": start.isoformat(),
        "end": end.isoformat(),
        "notification": row,
    }
    print(json.dumps(payload, ensure_ascii=False, indent=2, default=str))

    if row is None:
        raise SystemExit("No se creó la notificación")
    if row["status"] != "sent":
        raise SystemExit(
            f"La notificación quedó en estado {row['status']}; "
            "revisa SNS_TOPIC_ARN, ALERT_EMAIL y las credenciales AWS"
        )

    with open(OUT, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=2, default=str)
        handle.write("\n")
    print(f"OK: notificación {row['id']} enviada a {row['recipient']}")


if __name__ == "__main__":
    main()
