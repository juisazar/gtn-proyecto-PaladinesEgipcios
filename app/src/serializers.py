from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def format_dt(value, timezone_name):
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=ZoneInfo("UTC"))
    return value.astimezone(ZoneInfo(timezone_name)).isoformat()


def serialize_user(user):
    return {
        "id": user["id"],
        "email": user["email"],
        "full_name": user["full_name"],
        "role": user["role"],
    }


def serialize_room(room):
    return {
        "id": room["id"],
        "code": room["code"],
        "name": room["name"],
        "building": room["building"],
        "capacity": room["capacity"],
        "min_students": room["min_students"],
        "opens_at": room["opens_at"].strftime("%H:%M"),
        "closes_at": room["closes_at"].strftime("%H:%M"),
        "slot_minutes": room["slot_minutes"],
        "max_hours": room["max_hours"],
        "active": room["active"],
    }


def _can_manage_reservation(reservation, user, timezone_name, deadline_hours):
    if reservation["status"] != "active":
        return False
    if user["role"] == "admin":
        return True
    if reservation["requester_id"] != user["id"]:
        return False

    start = reservation["during"].lower
    if start.tzinfo is None:
        start = start.replace(tzinfo=ZoneInfo("UTC"))
    now = datetime.now(ZoneInfo(timezone_name))
    return start >= now + timedelta(hours=deadline_hours)


def serialize_reservation(reservation, user, timezone_name, deadline_hours):
    return {
        "id": reservation["id"],
        "room": reservation["room"],
        "requester": reservation["requester"],
        "start": format_dt(reservation["during"].lower, timezone_name),
        "end": format_dt(reservation["during"].upper, timezone_name),
        "attendees": reservation["attendees"],
        "purpose": reservation["purpose"],
        "status": reservation["status"],
        "created_at": format_dt(reservation["created_at"], timezone_name),
        "updated_at": format_dt(reservation["updated_at"], timezone_name),
        "cancelled_at": format_dt(reservation["cancelled_at"], timezone_name),
        "cancel_reason": reservation["cancel_reason"],
        "can_cancel": _can_manage_reservation(
            reservation, user, timezone_name, deadline_hours
        ),
        "can_move": _can_manage_reservation(
            reservation, user, timezone_name, deadline_hours
        ),
    }
