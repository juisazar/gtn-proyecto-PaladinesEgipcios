from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from flask import Blueprint, current_app, jsonify, request

from db import get_db
from errors import error_response

bp = Blueprint("availability", __name__, url_prefix="/api")
MAX_DAYS = 14


def _parse_date(value, field):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        raise ValueError(field) from None


def _parse_optional_int(value, field):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except ValueError:
        raise ValueError(field) from None


def _build_slots(room, day, tz, occupied):
    current = datetime.combine(day, room["opens_at"], tzinfo=tz)
    closing = datetime.combine(day, room["closes_at"], tzinfo=tz)
    step = timedelta(minutes=room["slot_minutes"])
    slots = []
    while step.total_seconds() > 0 and current + step <= closing:
        end = current + step
        status = "occupied" if any(start < end and finish > current for start, finish in occupied) else "free"
        slots.append({"start": current.isoformat(), "end": end.isoformat(), "status": status})
        current = end
    return slots


@bp.get("/availability")
def availability():
    fields = {}
    try:
        date_from = _parse_date(request.args.get("from"), "from")
    except ValueError as exc:
        fields[str(exc)] = "Fecha requerida con formato YYYY-MM-DD."
    try:
        date_to = _parse_date(request.args.get("to"), "to")
    except ValueError as exc:
        fields[str(exc)] = "Fecha requerida con formato YYYY-MM-DD."
    try:
        room_id = _parse_optional_int(request.args.get("room_id"), "room_id")
    except ValueError as exc:
        fields[str(exc)] = "Debe ser un entero."
        room_id = None
    try:
        min_capacity = _parse_optional_int(request.args.get("min_capacity"), "min_capacity")
    except ValueError as exc:
        fields[str(exc)] = "Debe ser un entero."
        min_capacity = None
    if fields:
        return error_response("validation_error", "Revisa los parámetros de la consulta.", 400, {"fields": fields})
    if room_id is not None and room_id < 1:
        fields["room_id"] = "Debe ser un entero positivo."
    if min_capacity is not None and min_capacity < 0:
        fields["min_capacity"] = "No puede ser negativo."
    if fields:
        return error_response("validation_error", "Revisa los parámetros de la consulta.", 400, {"fields": fields})
    if date_to < date_from or (date_to - date_from).days + 1 > MAX_DAYS:
        return error_response("invalid_date_range", f"El rango debe ser válido y no superar {MAX_DAYS} días inclusivos.", 400)

    conditions = ["active = TRUE"]
    params = []
    if room_id is not None:
        conditions.append("id = %s")
        params.append(room_id)
    building = request.args.get("building")
    if building:
        conditions.append("lower(building) = lower(%s)")
        params.append(building)

    conn = get_db()
    with conn.cursor() as cur:
        cur.execute(f"SELECT * FROM rooms WHERE {' AND '.join(conditions)} ORDER BY code", tuple(params))
        rooms = cur.fetchall()
        tz_name = current_app.config["APP_TIMEZONE"]
        tz = ZoneInfo(tz_name)
        range_start = datetime.combine(date_from, time.min, tzinfo=tz)
        range_end = datetime.combine(date_to + timedelta(days=1), time.min, tzinfo=tz)
        items = []
        for room in rooms:
            if min_capacity is not None and room["capacity"] < min_capacity:
                continue
            cur.execute(
                """SELECT lower(during) AS starts, upper(during) AS ends
                   FROM reservations
                   WHERE room_id = %s AND status = 'active'
                     AND during && tstzrange(%s, %s, '[)')""",
                (room["id"], range_start, range_end),
            )
            occupied = [(row["starts"], row["ends"]) for row in cur.fetchall()]
            days = []
            day = date_from
            while day <= date_to:
                days.append({"date": day.isoformat(), "slots": _build_slots(room, day, tz, occupied)})
                day += timedelta(days=1)
            items.append({"room": {key: room[key] for key in ("id", "code", "name", "building", "capacity", "min_students")}, "days": days})

    return jsonify({"from": date_from.isoformat(), "to": date_to.isoformat(), "timezone": tz_name, "items": items})
