import logging
import os
import unittest
import uuid
from datetime import datetime, timedelta
from unittest import mock
from zoneinfo import ZoneInfo

import psycopg
from werkzeug.security import generate_password_hash

from app import app
from db import get_db
from init_db import _seed_users
from notifications import notify_last_minute
from reservations import _fetch_reservation

TZ = ZoneInfo("America/Bogota")


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(
            TESTING=True,
            SNS_TOPIC_ARN="",
            ALERT_EMAIL=os.getenv("SEED_ADMIN_EMAIL", "admin@example.com"),
            LAST_MINUTE_HOURS=24,
        )
        logging.getLogger("notifications").setLevel(logging.CRITICAL)
        logging.getLogger("auth").setLevel(logging.CRITICAL)
        _seed_users()

    def setUp(self):
        self.admin_client, self.admin_csrf = self._login(
            os.getenv("SEED_ADMIN_EMAIL", "admin@example.com"),
            os.getenv("SEED_ADMIN_PASSWORD", "Admin1234!"),
        )
        self.docente_client, self.docente_csrf = self._login(
            os.getenv("SEED_DOCENTE_EMAIL", "docente@example.com"),
            os.getenv("SEED_DOCENTE_PASSWORD", "Docente1234!"),
        )
        self.student_client, self.student_csrf = self._login(
            os.getenv("SEED_ESTUDIANTE_EMAIL", "estudiante@example.com"),
            os.getenv("SEED_ESTUDIANTE_PASSWORD", "Estudiante1234!"),
        )

        self.room_code = f"LAB-TEST-{uuid.uuid4().hex[:6].upper()}"
        self.room_payload = {
            "code": self.room_code,
            "name": "Sala de pruebas",
            "building": "Bloque T",
            "capacity": 15,
            "min_students": 10,
            "opens_at": "06:00",
            "closes_at": "22:00",
            "slot_minutes": 120,
            "max_hours": 4,
            "active": True,
        }
        response = self.admin_client.post(
            "/api/rooms",
            json=self.room_payload,
            headers={"X-CSRFToken": self.admin_csrf},
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        self.room_id = response.get_json()["id"]
        self.extra_room_ids = []
        self.docente_user_id = self._user_id(
            os.getenv("SEED_DOCENTE_EMAIL", "docente@example.com")
        )
        self.start, self.end = self._next_slot()

    def tearDown(self):
        database_url = os.environ["DATABASE_URL"]
        room_ids = [self.room_id] + getattr(self, "extra_room_ids", [])
        with psycopg.connect(database_url) as conn:
            with conn.cursor() as cur:
                for room_id in room_ids:
                    cur.execute(
                        """
                        DELETE FROM reservation_events
                        WHERE reservation_id IN (
                          SELECT id FROM reservations WHERE room_id = %s
                        )
                        """,
                        (room_id,),
                    )
                    cur.execute(
                        """
                        DELETE FROM notifications
                        WHERE reservation_id IN (
                          SELECT id FROM reservations WHERE room_id = %s
                        )
                        """,
                        (room_id,),
                    )
                    cur.execute(
                        "DELETE FROM reservations WHERE room_id = %s",
                        (room_id,),
                    )
                    cur.execute("DELETE FROM rooms WHERE id = %s", (room_id,))
                cur.execute("DELETE FROM login_attempts")
            conn.commit()

    def _login(self, email, password):
        client = app.test_client()
        response = client.get("/api/auth/csrf")
        self.assertEqual(response.status_code, 200)
        token = response.get_json()["csrf_token"]
        response = client.post(
            "/api/auth/login",
            json={"email": email, "password": password},
            headers={"X-CSRFToken": token},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        return client, response.get_json()["csrf_token"]

    def _user_id(self, email):
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id FROM users WHERE lower(email) = lower(%s)", (email,))
                return cur.fetchone()[0]

    def _insert_reservation(self, start, end, requester_id=None):
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO reservations
                       (room_id, requester_id, during, attendees, purpose)
                       VALUES (%s, %s, tstzrange(%s, %s, '[)'), 12, %s)
                       RETURNING id""",
                    (self.room_id, requester_id or self.docente_user_id, start, end, "Prueba de plazo"),
                )
                reservation_id = cur.fetchone()[0]
            conn.commit()
        return reservation_id

    def _next_slot(self):
        day = datetime.now(TZ) + timedelta(days=1)
        start = day.replace(hour=8, minute=0, second=0, microsecond=0)
        return start, start + timedelta(hours=2)

    def _reservation_payload(self, attendees=12):
        return {
            "room_id": self.room_id,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "attendees": attendees,
            "purpose": "Prueba automatizada",
        }

    def _create_reservation(self, attendees=12):
        return self.docente_client.post(
            "/api/reservations",
            json=self._reservation_payload(attendees),
            headers={"X-CSRFToken": self.docente_csrf},
        )

    def _create_room(self, capacity, min_students=10):
        code = f"LAB-SUG-{uuid.uuid4().hex[:6].upper()}"
        payload = {
            "code": code,
            "name": "Sala sugeridor",
            "building": "Bloque S",
            "capacity": capacity,
            "min_students": min_students,
            "opens_at": "06:00",
            "closes_at": "22:00",
            "slot_minutes": 120,
            "max_hours": 4,
            "active": True,
        }
        response = self.admin_client.post(
            "/api/rooms",
            json=payload,
            headers={"X-CSRFToken": self.admin_csrf},
        )
        self.assertEqual(response.status_code, 201, response.get_json())
        room_id = response.get_json()["id"]
        self.extra_room_ids.append(room_id)
        return room_id, code

    def _suggest(self, attendees=12, start=None, end=None, client=None):
        return (client or self.docente_client).get(
            "/api/rooms/suggest",
            query_string={
                "start": (start or self.start).isoformat(),
                "end": (end or self.end).isoformat(),
                "attendees": attendees,
            },
        )

    def _notification_row(self, reservation_id):
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT status, recipient, sent_at, detail
                    FROM notifications
                    WHERE reservation_id = %s
                    """,
                    (reservation_id,),
                )
                return cur.fetchone()

    def _set_sns(self, topic_arn, alert_email="admin@example.com"):
        previous = (
            app.config.get("SNS_TOPIC_ARN"),
            app.config.get("ALERT_EMAIL"),
        )
        app.config.update(
            SNS_TOPIC_ARN=topic_arn,
            ALERT_EMAIL=alert_email,
        )
        self.addCleanup(
            lambda: app.config.update(
                SNS_TOPIC_ARN=previous[0],
                ALERT_EMAIL=previous[1],
            )
        )

    def test_health_and_ready(self):
        client = app.test_client()
        self.assertEqual(client.get("/health").status_code, 200)
        ready = client.get("/ready")
        self.assertEqual(ready.status_code, 200, ready.get_json())
        self.assertEqual(ready.get_json()["database"], "ok")

    def test_security_headers(self):
        response = app.test_client().get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.headers.get("X-Content-Type-Options"), "nosniff"
        )
        self.assertEqual(response.headers.get("X-Frame-Options"), "DENY")
        self.assertIn(
            "default-src 'self'", response.headers.get("Content-Security-Policy")
        )
        self.assertEqual(
            response.headers.get("Referrer-Policy"),
            "strict-origin-when-cross-origin",
        )

    def test_login_rate_limit(self):
        email = f"lock-{uuid.uuid4().hex[:8]}@example.com"
        client = app.test_client()
        token = client.get("/api/auth/csrf").get_json()["csrf_token"]

        for _ in range(5):
            response = client.post(
                "/api/auth/login",
                json={"email": email, "password": "incorrecta"},
                headers={"X-CSRFToken": token},
            )
            self.assertEqual(response.status_code, 401, response.get_json())

        response = client.post(
            "/api/auth/login",
            json={"email": email, "password": "incorrecta"},
            headers={"X-CSRFToken": token},
        )
        self.assertEqual(response.status_code, 429, response.get_json())
        self.assertEqual(
            response.get_json()["error"]["code"], "too_many_attempts"
        )

    def test_public_rooms(self):
        response = app.test_client().get("/api/rooms")
        self.assertEqual(response.status_code, 200)
        self.assertIn(self.room_code, [r["code"] for r in response.get_json()["items"]])

    def test_student_cannot_create_room(self):
        response = self.student_client.post(
            "/api/rooms",
            json=self.room_payload,
            headers={"X-CSRFToken": self.student_csrf},
        )
        self.assertEqual(response.status_code, 403)
        self.assertEqual(response.get_json()["error"]["code"], "forbidden")

    def test_admin_can_update_and_deactivate_room(self):
        payload = dict(self.room_payload)
        payload["name"] = "Sala actualizada"
        response = self.admin_client.put(
            f"/api/rooms/{self.room_id}",
            json=payload,
            headers={"X-CSRFToken": self.admin_csrf},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["name"], "Sala actualizada")

        response = self.admin_client.delete(
            f"/api/rooms/{self.room_id}",
            headers={"X-CSRFToken": self.admin_csrf},
        )
        self.assertEqual(response.status_code, 204)

        response = app.test_client().get(f"/api/rooms/{self.room_id}")
        self.assertEqual(response.status_code, 404)

    def test_create_reservation_returns_201(self):
        response = self._create_reservation()
        self.assertEqual(response.status_code, 201, response.get_json())
        body = response.get_json()
        self.assertEqual(body["status"], "active")
        self.assertEqual(body["room"]["id"], self.room_id)
        self.assertEqual(body["attendees"], 12)

    def test_overlap_returns_409(self):
        first = self._create_reservation()
        self.assertEqual(first.status_code, 201, first.get_json())

        second = self._create_reservation()
        self.assertEqual(second.status_code, 409, second.get_json())
        self.assertEqual(
            second.get_json()["error"]["code"],
            "reservation_overlap",
        )

        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT count(*) AS total FROM reservations WHERE room_id = %s",
                    (self.room_id,),
                )
                self.assertEqual(cur.fetchone()[0], 1)

    def test_attendees_below_minimum_returns_422(self):
        response = self._create_reservation(attendees=9)
        self.assertEqual(response.status_code, 422, response.get_json())
        self.assertEqual(
            response.get_json()["error"]["code"],
            "attendees_below_minimum",
        )

    def test_attendees_above_capacity_returns_422(self):
        response = self._create_reservation(attendees=16)
        self.assertEqual(response.status_code, 422, response.get_json())
        self.assertEqual(
            response.get_json()["error"]["code"],
            "attendees_above_capacity",
        )

    def test_unauthenticated_cannot_reserve(self):
        response = app.test_client().post(
            "/api/reservations",
            json=self._reservation_payload(),
        )
        self.assertEqual(response.status_code, 401)

    def test_student_cannot_reserve(self):
        response = self.student_client.post(
            "/api/reservations",
            json=self._reservation_payload(),
            headers={"X-CSRFToken": self.student_csrf},
        )
        self.assertEqual(response.status_code, 403)

    def test_list_reservations_returns_created(self):
        created = self._create_reservation()
        self.assertEqual(created.status_code, 201, created.get_json())

        response = self.docente_client.get("/api/reservations")
        self.assertEqual(response.status_code, 200, response.get_json())
        ids = [item["id"] for item in response.get_json()["items"]]
        self.assertIn(created.get_json()["id"], ids)

    def test_get_reservation_detail(self):
        created = self._create_reservation()
        self.assertEqual(created.status_code, 201, created.get_json())

        response = self.docente_client.get(
            f"/api/reservations/{created.get_json()['id']}"
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["id"], created.get_json()["id"])

    def test_docente_cannot_scope_all(self):
        response = self.docente_client.get("/api/reservations?scope=all")
        self.assertEqual(response.status_code, 403)

    def test_duplicate_room_code_returns_409(self):
        response = self.admin_client.post(
            "/api/rooms",
            json=self.room_payload,
            headers={"X-CSRFToken": self.admin_csrf},
        )
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.get_json()["error"]["code"],
            "room_code_exists",
        )

    def test_invalid_room_returns_404(self):
        payload = self._reservation_payload()
        payload["room_id"] = 999999
        response = self.docente_client.post(
            "/api/reservations",
            json=payload,
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 404)

    def test_cancel_reservation_and_audit_event(self):
        created = self._create_reservation()
        self.assertEqual(created.status_code, 201, created.get_json())
        reservation_id = created.get_json()["id"]
        response = self.docente_client.patch(
            f"/api/reservations/{reservation_id}/cancel", json={"reason": "Cambio de clase"},
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["status"], "cancelled")
        self.assertEqual(response.get_json()["cancel_reason"], "Cambio de clase")
        self.assertIsNotNone(response.get_json()["cancelled_at"])
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT event_type FROM reservation_events WHERE reservation_id = %s", (reservation_id,))
                self.assertIn("cancelled", [row[0] for row in cur.fetchall()])
        self.assertEqual(self._create_reservation().status_code, 201)

    def test_cancel_after_deadline_fails_but_admin_can_cancel(self):
        start = (datetime.now(TZ) + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        reservation_id = self._insert_reservation(start, start + timedelta(hours=1))
        response = self.docente_client.patch(
            f"/api/reservations/{reservation_id}/cancel", json={},
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 422, response.get_json())
        self.assertEqual(response.get_json()["error"]["code"], "cancel_deadline_passed")
        response = self.admin_client.patch(
            f"/api/reservations/{reservation_id}/cancel", json={},
            headers={"X-CSRFToken": self.admin_csrf},
        )
        self.assertEqual(response.status_code, 200, response.get_json())

    def test_cancel_twice_returns_422(self):
        created = self._create_reservation()
        reservation_id = created.get_json()["id"]
        headers = {"X-CSRFToken": self.docente_csrf}
        first = self.docente_client.patch(f"/api/reservations/{reservation_id}/cancel", json={}, headers=headers)
        self.assertEqual(first.status_code, 200, first.get_json())
        second = self.docente_client.patch(f"/api/reservations/{reservation_id}/cancel", json={}, headers=headers)
        self.assertEqual(second.status_code, 422, second.get_json())
        self.assertEqual(second.get_json()["error"]["code"], "reservation_not_active")

    def test_student_cannot_cancel(self):
        created = self._create_reservation()
        response = self.student_client.patch(
            f"/api/reservations/{created.get_json()['id']}/cancel", json={},
            headers={"X-CSRFToken": self.student_csrf},
        )
        self.assertEqual(response.status_code, 403, response.get_json())

    def test_other_docente_cannot_cancel_reservation(self):
        email = f"other-{uuid.uuid4().hex[:8]}@example.com"
        password = "Docente1234!"
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """INSERT INTO users (email, full_name, role, password_hash)
                       VALUES (%s, %s, 'docente', %s) RETURNING id""",
                    (email, "Docente alterno", generate_password_hash(password)),
                )
                other_user_id = cur.fetchone()[0]
            conn.commit()
        try:
            created = self._create_reservation()
            other_client, other_csrf = self._login(email, password)
            response = other_client.patch(
                f"/api/reservations/{created.get_json()['id']}/cancel", json={},
                headers={"X-CSRFToken": other_csrf},
            )
            self.assertEqual(response.status_code, 403, response.get_json())
        finally:
            with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
                with conn.cursor() as cur:
                    cur.execute("DELETE FROM users WHERE id = %s", (other_user_id,))
                conn.commit()

    def test_move_reservation_preserves_id_and_audits(self):
        created = self._create_reservation()
        reservation_id = created.get_json()["id"]
        start, end = self.start + timedelta(hours=2), self.end + timedelta(hours=2)
        response = self.docente_client.patch(
            f"/api/reservations/{reservation_id}/move", json={"start": start.isoformat(), "end": end.isoformat()},
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["id"], reservation_id)
        self.assertEqual(datetime.fromisoformat(response.get_json()["start"]), start)
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT event_type FROM reservation_events WHERE reservation_id = %s", (reservation_id,))
                self.assertIn("moved", [row[0] for row in cur.fetchall()])

    def test_move_overlap_returns_409_and_keeps_original(self):
        first = self._create_reservation()
        second_start, second_end = self.start + timedelta(hours=2), self.end + timedelta(hours=2)
        payload = self._reservation_payload()
        payload.update(start=second_start.isoformat(), end=second_end.isoformat())
        second = self.docente_client.post("/api/reservations", json=payload, headers={"X-CSRFToken": self.docente_csrf})
        self.assertEqual(second.status_code, 201, second.get_json())
        reservation_id = first.get_json()["id"]
        response = self.docente_client.patch(
            f"/api/reservations/{reservation_id}/move", json={"start": second_start.isoformat(), "end": second_end.isoformat()},
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 409, response.get_json())
        detail = self.docente_client.get(f"/api/reservations/{reservation_id}")
        self.assertEqual(datetime.fromisoformat(detail.get_json()["start"]), self.start)

    def test_move_deadline_and_past_validation(self):
        start = (datetime.now(TZ) + timedelta(hours=1)).replace(minute=0, second=0, microsecond=0)
        reservation_id = self._insert_reservation(start, start + timedelta(hours=1))
        response = self.docente_client.patch(
            f"/api/reservations/{reservation_id}/move",
            json={"start": (start + timedelta(hours=2)).isoformat(), "end": (start + timedelta(hours=3)).isoformat()},
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 422, response.get_json())
        self.assertEqual(response.get_json()["error"]["code"], "move_deadline_passed")
        past = datetime.now(TZ) - timedelta(hours=1)
        response = self.docente_client.patch(
            f"/api/reservations/{reservation_id}/move", json={"start": past.isoformat(), "end": (past + timedelta(hours=1)).isoformat()},
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 422, response.get_json())

    def test_move_cancelled_reservation_returns_422(self):
        created = self._create_reservation()
        reservation_id = created.get_json()["id"]
        headers = {"X-CSRFToken": self.docente_csrf}
        self.docente_client.patch(f"/api/reservations/{reservation_id}/cancel", json={}, headers=headers)
        response = self.docente_client.patch(
            f"/api/reservations/{reservation_id}/move", json={"start": (self.start + timedelta(hours=2)).isoformat(), "end": (self.end + timedelta(hours=2)).isoformat()},
            headers=headers,
        )
        self.assertEqual(response.status_code, 422, response.get_json())
        self.assertEqual(response.get_json()["error"]["code"], "reservation_not_active")

    def test_availability_public_slots_and_privacy(self):
        self._create_reservation()
        day = self.start.date().isoformat()
        response = app.test_client().get(f"/api/availability?from={day}&to={day}&room_id={self.room_id}")
        self.assertEqual(response.status_code, 200, response.get_json())
        body = response.get_json()
        self.assertEqual(len(body["items"]), 1)
        statuses = [slot["status"] for slot in body["items"][0]["days"][0]["slots"]]
        self.assertIn("occupied", statuses)
        self.assertIn("free", statuses)
        text = response.get_data(as_text=True)
        self.assertNotIn("docente@example.com", text)
        self.assertNotIn("requester", text)
        self.assertNotIn("purpose", text)

    def test_availability_rejects_ranges_over_14_days_and_filters_capacity(self):
        day = self.start.date()
        response = app.test_client().get(f"/api/availability?from={day}&to={day + timedelta(days=14)}")
        self.assertEqual(response.status_code, 400, response.get_json())
        self.assertEqual(response.get_json()["error"]["code"], "invalid_date_range")
        response = app.test_client().get(f"/api/availability?from={day}&to={day}&min_capacity=999")
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertEqual(response.get_json()["items"], [])

    def test_availability_building_filter(self):
        day = self.start.date().isoformat()
        response = app.test_client().get(
            f"/api/availability?from={day}&to={day}&building=Bloque%20T"
        )
        self.assertEqual(response.status_code, 200, response.get_json())
        self.assertIn(self.room_id, [item["room"]["id"] for item in response.get_json()["items"]])


    def test_create_reservation_calls_last_minute_notification(self):
        with mock.patch("reservations.notify_last_minute") as notify:
            response = self._create_reservation()
        self.assertEqual(response.status_code, 201, response.get_json())
        notify.assert_called_once()

    def test_last_minute_notification_is_sent(self):
        self._set_sns("arn:aws:sns:us-east-1:123456789012:test")
        start = datetime.now(TZ) + timedelta(hours=1)
        reservation_id = self._insert_reservation(
            start, start + timedelta(hours=1)
        )

        with mock.patch("notifications.boto3.client") as client:
            client.return_value.publish.return_value = {"MessageId": "msg-123"}
            with app.app_context():
                conn = get_db()
                reservation = _fetch_reservation(conn, reservation_id)
                notify_last_minute(conn, reservation)

        row = self._notification_row(reservation_id)
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "sent")
        self.assertEqual(row[1], "admin@example.com")
        self.assertIsNotNone(row[2])
        self.assertEqual(row[3], "msg-123")
        client.return_value.publish.assert_called_once()
        kwargs = client.return_value.publish.call_args.kwargs
        self.assertEqual(
            kwargs["TopicArn"],
            "arn:aws:sns:us-east-1:123456789012:test",
        )
        self.assertIn("Reserva de última hora", kwargs["Subject"])

    def test_last_minute_notification_failure_is_recorded(self):
        self._set_sns("arn:aws:sns:us-east-1:123456789012:test")
        start = datetime.now(TZ) + timedelta(hours=1)
        reservation_id = self._insert_reservation(
            start, start + timedelta(hours=1)
        )

        with mock.patch("notifications.boto3.client") as client:
            client.return_value.publish.side_effect = Exception("SNS caído")
            with app.app_context():
                conn = get_db()
                reservation = _fetch_reservation(conn, reservation_id)
                notify_last_minute(conn, reservation)

        row = self._notification_row(reservation_id)
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "failed")
        self.assertEqual(row[3], "Error al publicar en SNS")

        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "SELECT status FROM reservations WHERE id = %s",
                    (reservation_id,),
                )
                self.assertEqual(cur.fetchone()[0], "active")

    def test_notification_not_created_outside_last_minute_window(self):
        self._set_sns("arn:aws:sns:us-east-1:123456789012:test")
        start = datetime.now(TZ) + timedelta(hours=48)
        reservation_id = self._insert_reservation(
            start, start + timedelta(hours=1)
        )

        with mock.patch("notifications.boto3.client") as client:
            with app.app_context():
                conn = get_db()
                reservation = _fetch_reservation(conn, reservation_id)
                notify_last_minute(conn, reservation)

        self.assertIsNone(self._notification_row(reservation_id))
        client.assert_not_called()

    def test_notification_stays_pending_without_sns_topic(self):
        self._set_sns("")
        start = datetime.now(TZ) + timedelta(hours=1)
        reservation_id = self._insert_reservation(
            start, start + timedelta(hours=1)
        )

        with mock.patch("notifications.boto3.client") as client:
            with app.app_context():
                conn = get_db()
                reservation = _fetch_reservation(conn, reservation_id)
                notify_last_minute(conn, reservation)

        row = self._notification_row(reservation_id)
        self.assertIsNotNone(row)
        self.assertEqual(row[0], "pending")
        client.assert_not_called()

    def test_admin_can_list_notifications(self):
        start = datetime.now(TZ) + timedelta(hours=1)
        reservation_id = self._insert_reservation(
            start, start + timedelta(hours=1)
        )
        with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO notifications
                      (reservation_id, kind, recipient, status)
                    VALUES (%s, 'last_minute', %s, 'pending')
                    """,
                    (reservation_id, "admin@example.com"),
                )
            conn.commit()

        response = self.admin_client.get("/api/admin/notifications")
        self.assertEqual(response.status_code, 200, response.get_json())
        body = response.get_json()
        self.assertTrue(
            any(
                item["reservation_id"] == reservation_id
                for item in body["items"]
            )
        )

        response = self.docente_client.get("/api/admin/notifications")
        self.assertEqual(response.status_code, 403)

    def test_suggest_requires_auth_and_role(self):
        query = {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "attendees": 12,
        }
        response = app.test_client().get(
            "/api/rooms/suggest", query_string=query
        )
        self.assertEqual(response.status_code, 401)

        response = self.student_client.get(
            "/api/rooms/suggest", query_string=query
        )
        self.assertEqual(response.status_code, 403)

        response = self.docente_client.get(
            "/api/rooms/suggest", query_string=query
        )
        self.assertEqual(response.status_code, 200, response.get_json())

        response = self.admin_client.get(
            "/api/rooms/suggest", query_string=query
        )
        self.assertEqual(response.status_code, 200, response.get_json())

    def test_suggest_returns_ordered_rooms(self):
        room_small, code_small = self._create_room(13)
        room_medium, code_medium = self._create_room(14)

        response = self._suggest(attendees=12)
        self.assertEqual(response.status_code, 200, response.get_json())
        body = response.get_json()
        items = body["items"]

        self.assertLessEqual(len(items), 3)
        self.assertGreaterEqual(len(items), 2)
        self.assertEqual(items[0]["room"]["code"], code_small)
        self.assertEqual(items[0]["score"], 1)
        self.assertEqual(
            items[0]["reason"],
            "Capacidad más ajustada: 13 puestos para 12 asistentes.",
        )
        self.assertEqual(items[1]["room"]["code"], code_medium)
        self.assertEqual(items[1]["score"], 2)
        self.assertNotIn("active", items[0]["room"])
        self.assertEqual(body["total"], len(items))

    def test_suggest_excludes_occupied_room(self):
        room_small, code_small = self._create_room(13)
        _room_medium, code_medium = self._create_room(14)

        payload = {
            "room_id": room_small,
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "attendees": 12,
            "purpose": "Ocupar sala para el sugeridor",
        }
        response = self.docente_client.post(
            "/api/reservations",
            json=payload,
            headers={"X-CSRFToken": self.docente_csrf},
        )
        self.assertEqual(response.status_code, 201, response.get_json())

        response = self._suggest(attendees=12)
        self.assertEqual(response.status_code, 200, response.get_json())
        codes = [item["room"]["code"] for item in response.get_json()["items"]]
        self.assertNotIn(code_small, codes)
        self.assertIn(code_medium, codes)

    def test_suggest_returns_empty_when_no_room_fits(self):
        response = self._suggest(attendees=999)
        self.assertEqual(response.status_code, 200, response.get_json())
        body = response.get_json()
        self.assertEqual(body["items"], [])
        self.assertEqual(body["total"], 0)

    def test_suggest_respects_capacity_filter(self):
        response = self._suggest(attendees=16)
        self.assertEqual(response.status_code, 200, response.get_json())
        items = response.get_json()["items"]
        self.assertTrue(items)
        for item in items:
            self.assertGreaterEqual(item["room"]["capacity"], 16)
            self.assertLessEqual(item["room"]["min_students"], 16)

    def test_suggest_validates_query_params(self):
        base = {
            "start": self.start.isoformat(),
            "end": self.end.isoformat(),
            "attendees": "12",
        }

        for field in ("start", "end", "attendees"):
            params = dict(base)
            params.pop(field)
            response = self.docente_client.get(
                "/api/rooms/suggest", query_string=params
            )
            self.assertEqual(response.status_code, 400, response.get_json())
            self.assertEqual(
                response.get_json()["error"]["code"], "validation_error"
            )
            self.assertIn(
                field,
                response.get_json()["error"]["details"]["fields"],
            )

        params = dict(base)
        params["start"] = "no-es-fecha"
        response = self.docente_client.get(
            "/api/rooms/suggest", query_string=params
        )
        self.assertEqual(response.status_code, 400, response.get_json())

        params = dict(base)
        params["attendees"] = "abc"
        response = self.docente_client.get(
            "/api/rooms/suggest", query_string=params
        )
        self.assertEqual(response.status_code, 400, response.get_json())

        params = dict(base)
        params["start"] = self.end.isoformat()
        params["end"] = self.start.isoformat()
        response = self.docente_client.get(
            "/api/rooms/suggest", query_string=params
        )
        self.assertEqual(response.status_code, 422, response.get_json())
        self.assertEqual(
            response.get_json()["error"]["code"], "invalid_time_range"
        )

        past = datetime.now(TZ) - timedelta(hours=1)
        params = {
            "start": past.isoformat(),
            "end": (past + timedelta(hours=1)).isoformat(),
            "attendees": "12",
        }
        response = self.docente_client.get(
            "/api/rooms/suggest", query_string=params
        )
        self.assertEqual(response.status_code, 422, response.get_json())
        self.assertEqual(
            response.get_json()["error"]["code"], "reservation_in_past"
        )


if __name__ == "__main__":
    unittest.main()
