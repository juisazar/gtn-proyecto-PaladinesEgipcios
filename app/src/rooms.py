from datetime import time

import psycopg
from flask import Blueprint, jsonify, request

from auth import get_current_user, role_required, csrf_required
from db import get_db
from errors import error_response
from serializers import serialize_room

bp = Blueprint("rooms", __name__, url_prefix="/api/rooms")

REQUIRED_FIELDS = (
    "code",
    "name",
    "building",
    "capacity",
    "min_students",
    "opens_at",
    "closes_at",
    "slot_minutes",
    "max_hours",
)


def _parse_int(value, field, errors):
    if isinstance(value, bool):
        errors[field] = "Debe ser un número entero."
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        errors[field] = "Debe ser un número entero."
        return None


def _parse_room_payload(data):
    errors = {}

    for field in REQUIRED_FIELDS:
        if field not in data:
            errors[field] = "Campo requerido."

    if errors:
        return None, error_response(
            "validation_error",
            "Revisa los campos enviados.",
            400,
            {"fields": errors},
        )

    code = data["code"]
    name = data["name"]
    building = data["building"]
    if not isinstance(code, str) or not code.strip():
        errors["code"] = "Campo requerido."
    if not isinstance(name, str) or not name.strip():
        errors["name"] = "Campo requerido."
    if not isinstance(building, str) or not building.strip():
        errors["building"] = "Campo requerido."

    capacity = _parse_int(data["capacity"], "capacity", errors)
    min_students = _parse_int(data["min_students"], "min_students", errors)
    slot_minutes = _parse_int(data["slot_minutes"], "slot_minutes", errors)
    max_hours = _parse_int(data["max_hours"], "max_hours", errors)

    try:
        opens_at = time.fromisoformat(data["opens_at"])
    except (TypeError, ValueError):
        errors["opens_at"] = "Debe tener formato HH:MM."
        opens_at = None

    try:
        closes_at = time.fromisoformat(data["closes_at"])
    except (TypeError, ValueError):
        errors["closes_at"] = "Debe tener formato HH:MM."
        closes_at = None

    active = data.get("active", True)
    if not isinstance(active, bool):
        errors["active"] = "Debe ser booleano."

    if errors:
        return None, error_response(
            "validation_error",
            "Revisa los campos enviados.",
            400,
            {"fields": errors},
        )

    business_errors = {}
    if capacity <= 0:
        business_errors["capacity"] = "Debe ser mayor que cero."
    if min_students < 0:
        business_errors["min_students"] = "No puede ser negativo."
    if min_students > capacity:
        business_errors["min_students"] = "No puede superar la capacidad."
    if opens_at >= closes_at:
        business_errors["closes_at"] = "Debe ser mayor que opens_at."
    if slot_minutes <= 0:
        business_errors["slot_minutes"] = "Debe ser mayor que cero."
    if max_hours <= 0:
        business_errors["max_hours"] = "Debe ser mayor que cero."

    if opens_at < closes_at and slot_minutes > 0 and max_hours > 0:
        open_seconds = opens_at.hour * 3600 + opens_at.minute * 60 + opens_at.second
        close_seconds = (
            closes_at.hour * 3600 + closes_at.minute * 60 + closes_at.second
        )
        open_minutes = (close_seconds - open_seconds) / 60
        if slot_minutes > max_hours * 60:
            business_errors["slot_minutes"] = (
                "La franja no puede superar la duración máxima."
            )
        if max_hours * 60 > open_minutes:
            business_errors["max_hours"] = (
                "La duración máxima supera el horario de apertura."
            )

    if business_errors:
        return None, error_response(
            "invalid_room",
            "Las reglas de la sala no son válidas.",
            422,
            {"fields": business_errors},
        )

    return {
        "code": code.strip().upper(),
        "name": name.strip(),
        "building": building.strip(),
        "capacity": capacity,
        "min_students": min_students,
        "opens_at": opens_at,
        "closes_at": closes_at,
        "slot_minutes": slot_minutes,
        "max_hours": max_hours,
        "active": active,
    }, None


def _room_values(values):
    return (
        values["code"],
        values["name"],
        values["building"],
        values["capacity"],
        values["min_students"],
        values["opens_at"],
        values["closes_at"],
        values["slot_minutes"],
        values["max_hours"],
        values["active"],
    )


@bp.get("")
def list_rooms():
    include_inactive = request.args.get("include_inactive") == "1"
    user = get_current_user()

    if include_inactive and (user is None or user["role"] != "admin"):
        return error_response(
            "forbidden",
            "Solo un administrador puede ver salas inactivas.",
            403,
        )

    where = "" if include_inactive else "WHERE active = TRUE"
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM rooms {where} ORDER BY code")
        rooms = cur.fetchall()

    return jsonify(
        items=[serialize_room(room) for room in rooms],
        total=len(rooms),
    )


@bp.get("/<int:room_id>")
def get_room(room_id):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute("SELECT * FROM rooms WHERE id = %s", (room_id,))
        room = cur.fetchone()

    if room is None:
        return error_response("room_not_found", "La sala no existe.", 404)

    user = get_current_user()
    if not room["active"] and (user is None or user["role"] != "admin"):
        return error_response("room_not_found", "La sala no existe.", 404)

    return jsonify(serialize_room(room))


@bp.post("")
@role_required("admin")
@csrf_required
def create_room():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "validation_error",
            "El cuerpo debe ser un objeto JSON.",
            400,
        )

    values, error = _parse_room_payload(data)
    if error:
        return error

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO rooms
                  (code, name, building, capacity, min_students,
                   opens_at, closes_at, slot_minutes, max_hours, active)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING *
                """,
                _room_values(values),
            )
            room = cur.fetchone()
        conn.commit()
    except psycopg.errors.UniqueViolation:
        conn.rollback()
        return error_response(
            "room_code_exists",
            "Ya existe una sala con ese código.",
            409,
        )
    except psycopg.errors.CheckViolation:
        conn.rollback()
        return error_response(
            "invalid_room",
            "Las reglas de la sala no son válidas.",
            422,
        )

    return (
        jsonify(serialize_room(room)),
        201,
        {"Location": f"/api/rooms/{room['id']}"},
    )


@bp.put("/<int:room_id>")
@role_required("admin")
@csrf_required
def update_room(room_id):
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        return error_response(
            "validation_error",
            "El cuerpo debe ser un objeto JSON.",
            400,
        )

    values, error = _parse_room_payload(data)
    if error:
        return error

    conn = get_db()
    try:
        with conn.cursor() as cur:
            cur.execute(
                """
                UPDATE rooms
                SET code = %s, name = %s, building = %s, capacity = %s,
                    min_students = %s, opens_at = %s, closes_at = %s,
                    slot_minutes = %s, max_hours = %s, active = %s
                WHERE id = %s
                RETURNING *
                """,
                _room_values(values) + (room_id,),
            )
            room = cur.fetchone()
        conn.commit()
    except psycopg.errors.UniqueViolation:
        conn.rollback()
        return error_response(
            "room_code_exists",
            "Ya existe una sala con ese código.",
            409,
        )
    except psycopg.errors.CheckViolation:
        conn.rollback()
        return error_response(
            "invalid_room",
            "Las reglas de la sala no son válidas.",
            422,
        )

    if room is None:
        return error_response("room_not_found", "La sala no existe.", 404)

    return jsonify(serialize_room(room))


@bp.delete("/<int:room_id>")
@role_required("admin")
@csrf_required
def delete_room(room_id):
    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE rooms SET active = FALSE WHERE id = %s RETURNING id",
            (room_id,),
        )
        room = cur.fetchone()
    conn.commit()

    if room is None:
        return error_response("room_not_found", "La sala no existe.", 404)

    return "", 204
