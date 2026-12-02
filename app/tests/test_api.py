import os
import unittest
import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import psycopg

from app import app
from init_db import _seed_users

TZ = ZoneInfo("America/Bogota")


class ApiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        app.config.update(TESTING=True)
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
        self.start, self.end = self._next_slot()

    def tearDown(self):
        database_url = os.environ["DATABASE_URL"]
        with psycopg.connect(database_url) as conn:
            with conn.cursor() as cur:
                cur.execute(
                    """
                    DELETE FROM reservation_events
                    WHERE reservation_id IN (
                      SELECT id FROM reservations WHERE room_id = %s
                    )
                    """,
                    (self.room_id,),
                )
                cur.execute(
                    """
                    DELETE FROM notifications
                    WHERE reservation_id IN (
                      SELECT id FROM reservations WHERE room_id = %s
                    )
                    """,
                    (self.room_id,),
                )
                cur.execute(
                    "DELETE FROM reservations WHERE room_id = %s",
                    (self.room_id,),
                )
                cur.execute("DELETE FROM rooms WHERE id = %s", (self.room_id,))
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

    def test_health_and_ready(self):
        client = app.test_client()
        self.assertEqual(client.get("/health").status_code, 200)
        ready = client.get("/ready")
        self.assertEqual(ready.status_code, 200, ready.get_json())
        self.assertEqual(ready.get_json()["database"], "ok")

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


if __name__ == "__main__":
    unittest.main()
