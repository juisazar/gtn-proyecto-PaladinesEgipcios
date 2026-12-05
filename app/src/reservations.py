from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

import psycopg
from flask import Blueprint, current_app, jsonify, request

from auth import csrf_required, get_current_user, role_required
from db import get_db, set_actor
from errors import error_response
from notifications import notify_last_minute
from serializers import serialize_reservation

bp = Blueprint("reservations", __name__, url_prefix="/api/reservations")

RESERVATION_SELECT = """
SELECT r.id,
       r.during,
       r.attendees,
       r.purpose,
       r.status,
       r.created_at,
       r.updated_at,
       r.cancelled_at,
       r.cancel_reason,
       r.requester_id,
       json_build_object(
         'id', rm.id,
         'code', rm.code,
         'name', rm.name,
         'building', rm.building,
         'capacity', rm.capacity,
         'min_students', rm.min_students
       ) AS room,
       json_build_object(
         'id', u.id,
         'full_name', u.full_name,
         'email', u.email
       ) AS requester
FROM reservations r
JOIN rooms rm ON rm.id = r.room_id
JOIN users u ON u.id = r.requester_id
"""


def _fetch_reservation(conn, reservation_id):
    with conn.cursor() as cur:
        cur.execute(
            RESERVATION_SELECT + " WHERE r.id = %s",
            (reservation_id,),
        )
        return cur.fetchone()


def _serialize(reservation, user):
    return serialize_reservation(
        reservation,
        user,
        current_app.config["APP_TIMEZONE"],
        current_app.config["CANCEL_DEADLINE_HOURS"],
    )


def _parse_move_payload(data):
    errors = {}
    for field in ("start", "end"):
        if field not in data:
            errors[field] = "Campo requerido."

    parsed = {}
    for field in ("start", "end"):
        if field in data:
            try:
                value = datetime.fromisoformat(data[field])
            except (TypeError, ValueError):
                errors[field] = "Debe ser una fecha ISO 8601 con offset."
                continue
            if value.tzinfo is None:
                errors[field] = "Debe incluir offset de zona horaria."
            else:
                parsed[field] = value.astimezone(timezone.utc)

    if errors:
        return None, None, error_response(
            "validation_error",
            "Revisa los campos enviados.",
            400,
            {"fields": errors},
        )
    return parsed["start"], parsed["end"], None


def _deadline_passed(reservation, user):
    if user["role"] == "admin":
        return False
    start = reservation["during"].lower
    if start.tzinfo is None:
        start = start.replace(tzinfo=timezone.utc)
    deadline = datetime.now(timezone.utc) + timedelta(
        hours=current_app.config["CANCEL_DEADLINE_HOURS"]
    )
    return start < deadline


def _parse_int(value, field):
    if isinstance(value, bool):
        raise ValueError(field)
    return int(value)


def _parse_reservation_payload(data):
    errors = {}
    for field in ("room_id", "start", "end", "attendees"):
        if field not in data:
            errors[field] = "Campo requerido."

    if errors:
        return None, None, error_response(
            "validation_error",
            "Revisa los campos enviados.",
            400,
            {"fields": errors},
        )

    try:
        room_id = _parse_int(data["room_id"], "room_id")
    except (TypeError, ValueError):
        errors["room_id"] = "Debe ser un entero."

    try:
        attendees = _parse_int(data["attendees"], "attendees")
    except (TypeError, ValueError):
        errors["attendees"] = "Debe ser un entero."

    try:
        start = datetime.fromisoformat(data["start"])
    except (TypeError, ValueError):
        errors["start"] = "Debe ser una fecha ISO 8601 con offset."
        start = None

    try:
        end = datetime.fromisoformat(data["end"])
    except (TypeError, ValueError):
        errors["end"] = "Debe ser una fecha ISO 8601 con offset."
        end = None

    if start is not None and start.tzinfo is None:
        errors["start"] = "Debe incluir offset de zona horaria."
    if end is not None and end.tzinfo is None:
        errors["end"] = "Debe incluir offset de zona horaria."

    purpose = data.get("purpose")
    if purpose is not None and not isinstance(purpose, str):
        errors["purpose"] = "Debe ser texto."
    if isinstance(purpose, str) and len(purpose) > 200:
        errors["purpose"] = "No puede superar 200 caracteres."

    if errors:
        return None, None, error_response(
            "validation_error",
            "Revisa los campos enviados.",
            400,
            {"fields": errors},
        )

    return room_id, (start.astimezone(timezone.utc), end.astimezone(timezone.utc), attendees, purpose), None


def _validate_room_rules(room, start, end, attendees):
    if attendees < room["min_students"]:
        return error_response(
            "attendees_below_minimum",
            f"La sala exige un mínimo de {room['min_students']} estudiantes.",
            422,
            {
                "room_id": room["id"],
                "min_students": room["min_students"],
                "attendees": attendees,
            },
        )

    if attendees > room["capacity"]:
        return error_response(
            "attendees_above_capacity",
            f"La sala tiene una capacidad máxima de {room['capacity']}.",
            422,
            {
                "room_id": room["id"],
                "capacity": room["capacity"],
                "attendees": attendees,
            },
        )

    tz = ZoneInfo(current_app.config["APP_TIMEZONE"])
    local_start = start.astimezone(tz)
    local_end = end.astimezone(tz)

    if local_start.date() != local_end.date():
        return error_response(
            "outside_opening_hours",
            "La reserva debe comenzar y terminar el mismo día.",
            422,
        )

    if local_start.time() < room["opens_at"] or local_end.time() > room["closes_at"]:
        return error_response(
            "outside_opening_hours",
            "La reserva está fuera del horario de la sala.",
            422,
        )

    slot_seconds = room["slot_minutes"] * 60
    opening = datetime.combine(
        local_start.date(),
        room["opens_at"],
        tzinfo=tz,
    )
    if (local_start - opening) % timedelta(seconds=slot_seconds) != timedelta(0):
        return error_response(
            "slot_misaligned",
            "La reserva debe alinearse con las franjas de la sala.",
            422,
        )

    duration = end - start
    if duration % timedelta(seconds=slot_seconds) != timedelta(0):
        return error_response(
            "slot_misaligned",
            "La duración debe ser un múltiplo de la franja de la sala.",
            422,
        )

    if duration > timedelta(hours=room["max_hours"]):
        return error_response(
            "duration_exceeds_max",
            f"La duración máxima es de {room['max_hours']} horas.",
            422,
        )

    return None


@bp.post("")
@role_required("docente", "admin")
@csrf_required
def create_reservation():
    user = get_current_user()
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "validation_error",
            "El cuerpo debe ser un objeto JSON.",
            400,
        )

    room_id, parsed, error = _parse_reservation_payload(data)
    if error:
        return error

    start, end, attendees, purpose = parsed
    if start >= end:
        return error_response(
            "invalid_time_range",
            "La hora de inicio debe ser anterior a la hora de fin.",
            422,
        )
    if start <= datetime.now(timezone.utc):
        return error_response(
            "reservation_in_past",
            "La reserva debe comenzar en el futuro.",
            422,
        )

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT * FROM rooms WHERE id = %s FOR UPDATE",
                (room_id,),
            )
            room = cur.fetchone()

            if room is None:
                conn.rollback()
                return error_response(
                    "room_not_found",
                    "La sala no existe.",
                    404,
                )
            if not room["active"]:
                conn.rollback()
                return error_response(
                    "room_inactive",
                    "La sala no está activa.",
                    422,
                )

            rule_error = _validate_room_rules(room, start, end, attendees)
            if rule_error:
                conn.rollback()
                return rule_error

            set_actor(conn, user["id"])
            cur.execute(
                """
                INSERT INTO reservations
                  (room_id, requester_id, during, attendees, purpose)
                VALUES (%s, %s, tstzrange(%s, %s, '[)'), %s, %s)
                RETURNING id
                """,
                (room_id, user["id"], start, end, attendees, purpose),
            )
            reservation_id = cur.fetchone()["id"]

        conn.commit()
    except psycopg.errors.ExclusionViolation:
        conn.rollback()
        return error_response(
            "reservation_overlap",
            "La sala ya está reservada en esa franja.",
            409,
            {"room_id": room_id, "start": start.isoformat(), "end": end.isoformat()},
        )
    except psycopg.errors.CheckViolation:
        conn.rollback()
        return error_response(
            "invalid_reservation",
            "La reserva incumple las reglas de la base de datos.",
            422,
        )

    reservation = _fetch_reservation(conn, reservation_id)
    notify_last_minute(conn, reservation)
    return (
        jsonify(_serialize(reservation, user)),
        201,
        {"Location": f"/api/reservations/{reservation_id}"},
    )


@bp.get("")
@role_required("docente", "admin")
def list_reservations():
    user = get_current_user()
    status = request.args.get("status", "active")
    scope = request.args.get("scope", "own")
    if status not in ("active", "cancelled", "all"):
        return error_response(
            "validation_error",
            "Estado inválido.",
            400,
            {"fields": {"status": "Use active, cancelled o all."}},
        )
    if scope not in ("own", "all"):
        return error_response(
            "validation_error",
            "Scope inválido.",
            400,
            {"fields": {"scope": "Use own o all."}},
        )
    if scope == "all" and user["role"] != "admin":
        return error_response(
            "forbidden",
            "Solo un administrador puede ver todas las reservas.",
            403,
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

    from_value = request.args.get("from")
    to_value = request.args.get("to")
    if bool(from_value) != bool(to_value):
        return error_response(
            "validation_error",
            "Debes enviar from y to juntos.",
            400,
        )
    if from_value and to_value:
        try:
            from_date = date.fromisoformat(from_value)
            to_date = date.fromisoformat(to_value)
        except ValueError:
            return error_response(
                "invalid_date",
                "from y to deben tener formato YYYY-MM-DD.",
                400,
            )
        if from_date > to_date:
            return error_response(
                "invalid_date",
                "from no puede ser mayor que to.",
                400,
            )

    room_id = request.args.get("room_id")
    if room_id is not None:
        try:
            room_id = int(room_id)
        except ValueError:
            return error_response(
                "validation_error",
                "room_id debe ser un entero.",
                400,
            )

    conditions = ["1 = 1"]
    params = []
    if status != "all":
        conditions.append("r.status = %s")
        params.append(status)
    if scope == "own":
        conditions.append("r.requester_id = %s")
        params.append(user["id"])
    if room_id is not None:
        conditions.append("r.room_id = %s")
        params.append(room_id)
    if from_value and to_value:
        conditions.append(
            "r.during && tstzrange(%s::date, (%s::date + 1), '[)')"
        )
        params.extend((from_date, to_date))

    where_sql = " AND ".join(conditions)
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            f"SELECT count(*) AS total FROM reservations r WHERE {where_sql}",
            tuple(params),
        )
        total = cur.fetchone()["total"]

        cur.execute(
            RESERVATION_SELECT
            + f" WHERE {where_sql} ORDER BY lower(r.during) DESC LIMIT %s OFFSET %s",
            tuple(params) + (limit, offset),
        )
        reservations = cur.fetchall()

    return jsonify(
        items=[_serialize(item, user) for item in reservations],
        total=total,
        limit=limit,
        offset=offset,
    )


@bp.get("/<int:reservation_id>")
@role_required("docente", "admin")
def get_reservation(reservation_id):
    user = get_current_user()
    conn = get_db()
    reservation = _fetch_reservation(conn, reservation_id)
    if reservation is None:
        return error_response(
            "reservation_not_found",
            "La reserva no existe.",
            404,
        )
    if (
        user["role"] != "admin"
        and reservation["requester_id"] != user["id"]
    ):
        return error_response(
            "forbidden",
            "No puedes ver esta reserva.",
            403,
        )

    return jsonify(_serialize(reservation, user))


@bp.patch("/<int:reservation_id>/cancel")
@role_required("docente", "admin")
@csrf_required
def cancel_reservation(reservation_id):
    user = get_current_user()
    data = request.get_json(silent=True)
    if data is None:
        data = {}
    if not isinstance(data, dict):
        return error_response(
            "validation_error", "El cuerpo debe ser un objeto JSON.", 400
        )

    reason = data.get("reason")
    if reason is not None and not isinstance(reason, str):
        return error_response(
            "validation_error", "Revisa los campos enviados.", 400,
            {"fields": {"reason": "Debe ser texto."}},
        )
    if isinstance(reason, str) and len(reason) > 300:
        return error_response(
            "validation_error", "Revisa los campos enviados.", 400,
            {"fields": {"reason": "No puede superar 300 caracteres."}},
        )

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                RESERVATION_SELECT + " WHERE r.id = %s FOR UPDATE OF r",
                (reservation_id,),
            )
            reservation = cur.fetchone()
            if reservation is None:
                conn.rollback()
                return error_response("reservation_not_found", "La reserva no existe.", 404)
            if user["role"] != "admin" and reservation["requester_id"] != user["id"]:
                conn.rollback()
                return error_response("forbidden", "No puedes cancelar esta reserva.", 403)
            if reservation["status"] != "active":
                conn.rollback()
                return error_response("reservation_not_active", "La reserva ya no está activa.", 422)
            if _deadline_passed(reservation, user):
                conn.rollback()
                return error_response(
                    "cancel_deadline_passed",
                    f"Solo puedes cancelar con al menos {current_app.config['CANCEL_DEADLINE_HOURS']} horas de anticipación.",
                    422,
                    {"deadline_hours": current_app.config["CANCEL_DEADLINE_HOURS"]},
                )

            set_actor(conn, user["id"])
            cur.execute(
                """UPDATE reservations
                   SET status = 'cancelled', cancelled_at = now(), cancel_reason = %s
                   WHERE id = %s""",
                (reason, reservation_id),
            )
        conn.commit()
    except psycopg.errors.CheckViolation:
        conn.rollback()
        return error_response("invalid_reservation", "No se pudo cancelar la reserva.", 422)

    return jsonify(_serialize(_fetch_reservation(conn, reservation_id), user))


@bp.patch("/<int:reservation_id>/move")
@role_required("docente", "admin")
@csrf_required
def move_reservation(reservation_id):
    user = get_current_user()
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "validation_error", "El cuerpo debe ser un objeto JSON.", 400
        )
    start, end, error = _parse_move_payload(data)
    if error:
        return error
    if start >= end:
        return error_response("invalid_time_range", "La hora de inicio debe ser anterior a la hora de fin.", 422)
    if start <= datetime.now(timezone.utc):
        return error_response("reservation_in_past", "La reserva debe comenzar en el futuro.", 422)

    conn = get_db()
    reservation = None
    try:
        with conn.cursor() as cur:
            cur.execute(
                RESERVATION_SELECT + " WHERE r.id = %s FOR UPDATE OF r",
                (reservation_id,),
            )
            reservation = cur.fetchone()
            if reservation is None:
                conn.rollback()
                return error_response("reservation_not_found", "La reserva no existe.", 404)
            if user["role"] != "admin" and reservation["requester_id"] != user["id"]:
                conn.rollback()
                return error_response("forbidden", "No puedes mover esta reserva.", 403)
            if reservation["status"] != "active":
                conn.rollback()
                return error_response("reservation_not_active", "La reserva ya no está activa.", 422)
            if _deadline_passed(reservation, user):
                conn.rollback()
                return error_response(
                    "move_deadline_passed",
                    f"Solo puedes mover con al menos {current_app.config['CANCEL_DEADLINE_HOURS']} horas de anticipación.",
                    422,
                    {"deadline_hours": current_app.config["CANCEL_DEADLINE_HOURS"]},
                )

            room_id = reservation["room"]["id"]
            cur.execute("SELECT * FROM rooms WHERE id = %s FOR UPDATE", (room_id,))
            room = cur.fetchone()
            if room is None or not room["active"]:
                conn.rollback()
                return error_response("room_inactive", "La sala no está activa.", 422)
            rule_error = _validate_room_rules(room, start, end, reservation["attendees"])
            if rule_error:
                conn.rollback()
                return rule_error

            set_actor(conn, user["id"])
            cur.execute(
                "UPDATE reservations SET during = tstzrange(%s, %s, '[)') WHERE id = %s",
                (start, end, reservation_id),
            )
        conn.commit()
    except psycopg.errors.ExclusionViolation:
        conn.rollback()
        return error_response(
            "reservation_overlap", "La sala ya está reservada en esa franja.", 409,
            {"room_id": reservation["room"]["id"], "start": start.isoformat(), "end": end.isoformat()},
        )
    except psycopg.errors.CheckViolation:
        conn.rollback()
        return error_response("invalid_reservation", "La reserva incumple las reglas de la base de datos.", 422)

    reservation = _fetch_reservation(conn, reservation_id)
    notify_last_minute(conn, reservation)
    return jsonify(_serialize(reservation, user))
