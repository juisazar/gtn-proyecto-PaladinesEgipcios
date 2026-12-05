import logging
from datetime import datetime, timedelta, timezone

import boto3
from botocore.config import Config
from flask import Blueprint, current_app, jsonify, request

from auth import role_required
from db import get_db
from errors import error_response
from serializers import format_dt

logger = logging.getLogger(__name__)

bp = Blueprint("notifications", __name__, url_prefix="/api/admin")


def _recipient(conn):
    configured = (current_app.config.get("ALERT_EMAIL") or "").strip()
    if configured:
        return configured

    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT email
            FROM users
            WHERE role = 'admin' AND active = TRUE
            ORDER BY id
            LIMIT 1
            """
        )
        row = cur.fetchone()
    return row["email"] if row else None


def _is_last_minute(reservation):
    start = reservation["during"].lower
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    limit = datetime.now(timezone.utc) + timedelta(
        hours=current_app.config["LAST_MINUTE_HOURS"]
    )
    return start < limit


def _message(reservation):
    tz_name = current_app.config["APP_TIMEZONE"]
    room = reservation["room"]
    requester = reservation["requester"]
    return (
        "Reserva de última hora\n\n"
        f"Sala: {room['code']} - {room['name']} ({room['building']})\n"
        f"Inicio: {format_dt(reservation['during'].lower, tz_name)}\n"
        f"Fin: {format_dt(reservation['during'].upper, tz_name)}\n"
        f"Docente: {requester['full_name']} <{requester['email']}>\n"
        f"Asistentes: {reservation['attendees']}\n"
        f"Propósito: {reservation['purpose'] or 'No indicado'}\n"
    )


def _insert_pending(conn, reservation_id, recipient):
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO notifications (reservation_id, kind, recipient, status)
            VALUES (%s, 'last_minute', %s, 'pending')
            ON CONFLICT (reservation_id, kind) DO NOTHING
            RETURNING id
            """,
            (reservation_id, recipient),
        )
        row = cur.fetchone()
    conn.commit()
    return row["id"] if row else None


def _update(conn, notification_id, status, detail, sent=False):
    with conn.cursor() as cur:
        if sent:
            cur.execute(
                """
                UPDATE notifications
                SET status = %s, sent_at = now(), detail = %s
                WHERE id = %s
                """,
                (status, detail, notification_id),
            )
        else:
            cur.execute(
                "UPDATE notifications SET status = %s, detail = %s WHERE id = %s",
                (status, detail, notification_id),
            )
    conn.commit()


def notify_last_minute(conn, reservation):
    """Registra y publica la alerta sin interrumpir la reserva."""
    try:
        _notify_last_minute(conn, reservation)
    except Exception:
        conn.rollback()
        logger.exception("No se pudo procesar la notificación de última hora")


def _notify_last_minute(conn, reservation):
    if reservation["status"] != "active" or not _is_last_minute(reservation):
        return

    recipient = _recipient(conn)
    if not recipient:
        logger.warning("No hay administrador con correo para la alerta")
        return

    try:
        notification_id = _insert_pending(conn, reservation["id"], recipient)
    except Exception:
        conn.rollback()
        logger.exception("No se pudo registrar la notificación de última hora")
        return
    if notification_id is None:
        return

    topic_arn = (current_app.config.get("SNS_TOPIC_ARN") or "").strip()
    if not topic_arn:
        logger.info(
            "SNS_TOPIC_ARN vacío; notificación %s queda pendiente",
            notification_id,
        )
        return

    try:
        client = boto3.client(
            "sns",
            region_name=current_app.config["AWS_REGION"],
            config=Config(
                connect_timeout=2,
                read_timeout=5,
                retries={"max_attempts": 1},
            ),
        )
        response = client.publish(
            TopicArn=topic_arn,
            Subject=f"Reserva de última hora: {reservation['room']['code']}",
            Message=_message(reservation),
        )
        _update(conn, notification_id, "sent", response.get("MessageId"), sent=True)
    except Exception:
        logger.exception("No se pudo publicar la notificación %s", notification_id)
        try:
            _update(conn, notification_id, "failed", "Error al publicar en SNS")
        except Exception:
            conn.rollback()
            logger.exception("No se pudo actualizar la notificación %s", notification_id)


@bp.get("/notifications")
@role_required("admin")
def list_notifications():
    status = request.args.get("status", "all")
    if status not in ("all", "pending", "sent", "failed"):
        return error_response(
            "validation_error",
            "Estado inválido.",
            400,
            {"fields": {"status": "Use all, pending, sent o failed."}},
        )

    try:
        limit = min(int(request.args.get("limit", "50")), 100)
        offset = int(request.args.get("offset", "0"))
        if limit < 1 or offset < 0:
            raise ValueError
    except ValueError:
        return error_response(
            "validation_error",
            "Parámetros de paginación inválidos.",
            400,
        )

    conditions = []
    params = []
    if status != "all":
        conditions.append("status = %s")
        params.append(status)
    where = f" WHERE {' AND '.join(conditions)}" if conditions else ""

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT count(*) AS total FROM notifications{where}",
            tuple(params),
        )
        total = cur.fetchone()["total"]
        cur.execute(
            f"""
            SELECT id, reservation_id, kind, recipient, status, sent_at, detail
            FROM notifications{where}
            ORDER BY id DESC
            LIMIT %s OFFSET %s
            """,
            tuple(params) + (limit, offset),
        )
        rows = cur.fetchall()

    return jsonify(
        items=[
            {
                "id": row["id"],
                "reservation_id": row["reservation_id"],
                "kind": row["kind"],
                "recipient": row["recipient"],
                "status": row["status"],
                "sent_at": format_dt(
                    row["sent_at"], current_app.config["APP_TIMEZONE"]
                ),
                "detail": row["detail"],
            }
            for row in rows
        ],
        total=total,
        limit=limit,
        offset=offset,
    )
