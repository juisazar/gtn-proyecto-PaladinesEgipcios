-- ============================================================
-- Proyecto 09 · Reservas de Laboratorios
-- Esquema PostgreSQL
-- Archivo: app/db/schema.sql
--
-- Ejecutar sobre una base vacía.
-- Para reiniciar en local:
--   docker compose down -v
--   docker compose up --build
-- ============================================================

BEGIN;

CREATE EXTENSION IF NOT EXISTS btree_gist;

-- ------------------------------------------------------------
-- Función para actualizar updated_at
-- ------------------------------------------------------------
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at = now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- ------------------------------------------------------------
-- Usuarios
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS users (
  id BIGSERIAL PRIMARY KEY,
  email TEXT NOT NULL,
  full_name TEXT NOT NULL,
  role TEXT NOT NULL CHECK (role IN ('docente', 'estudiante', 'admin')),
  password_hash TEXT NOT NULL,
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT users_email_format CHECK (position('@' in email) > 1),
  CONSTRAINT users_full_name_not_empty CHECK (length(trim(full_name)) > 0)
);

CREATE UNIQUE INDEX IF NOT EXISTS users_email_lower_idx
  ON users (lower(email));

DROP TRIGGER IF EXISTS trg_users_updated_at ON users;
CREATE TRIGGER trg_users_updated_at
BEFORE UPDATE ON users
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ------------------------------------------------------------
-- Salas
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS rooms (
  id BIGSERIAL PRIMARY KEY,
  code TEXT NOT NULL UNIQUE,
  name TEXT NOT NULL,
  building TEXT NOT NULL,
  capacity INTEGER NOT NULL CHECK (capacity > 0),
  min_students INTEGER NOT NULL DEFAULT 10 CHECK (min_students >= 0),
  opens_at TIME NOT NULL,
  closes_at TIME NOT NULL,
  slot_minutes INTEGER NOT NULL DEFAULT 120 CHECK (slot_minutes > 0),
  max_hours INTEGER NOT NULL DEFAULT 4 CHECK (max_hours > 0),
  active BOOLEAN NOT NULL DEFAULT TRUE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT rooms_min_le_capacity CHECK (min_students <= capacity),
  CONSTRAINT rooms_hours_valid CHECK (opens_at < closes_at),
  CONSTRAINT rooms_slot_fits_max CHECK (slot_minutes <= max_hours * 60),
  CONSTRAINT rooms_max_fits_hours
    CHECK (max_hours * 60 <= EXTRACT(EPOCH FROM (closes_at - opens_at)) / 60)
);

DROP TRIGGER IF EXISTS trg_rooms_updated_at ON rooms;
CREATE TRIGGER trg_rooms_updated_at
BEFORE UPDATE ON rooms
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ------------------------------------------------------------
-- Reservas
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reservations (
  id BIGSERIAL PRIMARY KEY,
  room_id BIGINT NOT NULL REFERENCES rooms(id) ON DELETE RESTRICT,
  requester_id BIGINT NOT NULL REFERENCES users(id) ON DELETE RESTRICT,
  during TSTZRANGE NOT NULL,
  attendees INTEGER NOT NULL CHECK (attendees > 0),
  purpose TEXT,
  status TEXT NOT NULL DEFAULT 'active'
    CHECK (status IN ('active', 'cancelled')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  cancelled_at TIMESTAMPTZ,
  cancel_reason TEXT,
  CONSTRAINT reservations_range_not_empty
    CHECK (NOT isempty(during)),
  CONSTRAINT reservations_range_half_open
    CHECK (lower_inc(during) AND NOT upper_inc(during)),
  CONSTRAINT reservations_cancel_consistency
    CHECK ((status = 'cancelled') = (cancelled_at IS NOT NULL)),
  CONSTRAINT reservations_purpose_length
    CHECK (purpose IS NULL OR length(purpose) <= 200),
  CONSTRAINT reservations_cancel_reason_length
    CHECK (cancel_reason IS NULL OR length(cancel_reason) <= 300)
);

-- Núcleo de HU-06: no puede haber dos reservas activas
-- para la misma sala y el mismo rango de tiempo.
DO $$
BEGIN
  IF NOT EXISTS (
    SELECT 1
    FROM pg_constraint
    WHERE conname = 'no_overlap'
      AND conrelid = 'reservations'::regclass
  ) THEN
    ALTER TABLE reservations
      ADD CONSTRAINT no_overlap
      EXCLUDE USING gist (
        room_id WITH =,
        during WITH &&
      )
      WHERE (status = 'active');
  END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_reservations_requester
  ON reservations (requester_id);

CREATE INDEX IF NOT EXISTS idx_reservations_room
  ON reservations (room_id);

CREATE INDEX IF NOT EXISTS idx_reservations_status
  ON reservations (status);

CREATE INDEX IF NOT EXISTS idx_reservations_during_gist
  ON reservations USING gist (during)
  WHERE status = 'active';

DROP TRIGGER IF EXISTS trg_reservations_updated_at ON reservations;
CREATE TRIGGER trg_reservations_updated_at
BEFORE UPDATE ON reservations
FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- ------------------------------------------------------------
-- Historial de eventos de reservas
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS reservation_events (
  id BIGSERIAL PRIMARY KEY,
  reservation_id BIGINT NOT NULL REFERENCES reservations(id) ON DELETE CASCADE,
  event_type TEXT NOT NULL
    CHECK (event_type IN ('created', 'moved', 'cancelled')),
  actor_id BIGINT REFERENCES users(id) ON DELETE SET NULL,
  old_during TSTZRANGE,
  new_during TSTZRANGE,
  detail JSONB,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_reservation_events_reservation
  ON reservation_events (reservation_id);

-- Trigger de auditoría: created / moved / cancelled
-- La app puede ejecutar SET LOCAL app.user_id = <id> antes de la operación
-- para registrar el actor.
CREATE OR REPLACE FUNCTION log_reservation_event()
RETURNS TRIGGER AS $$
DECLARE
  actor BIGINT;
BEGIN
  actor := NULLIF(current_setting('app.user_id', true), '')::BIGINT;

  IF TG_OP = 'INSERT' THEN
    INSERT INTO reservation_events
      (reservation_id, event_type, actor_id, new_during)
    VALUES
      (NEW.id, 'created', actor, NEW.during);
    RETURN NEW;
  END IF;

  IF NEW.status = 'cancelled' AND OLD.status <> 'cancelled' THEN
    INSERT INTO reservation_events
      (reservation_id, event_type, actor_id, old_during, new_during, detail)
    VALUES
      (NEW.id, 'cancelled', actor, OLD.during, NEW.during,
       jsonb_build_object('reason', NEW.cancel_reason));
  ELSIF NOT (NEW.during = OLD.during) THEN
    INSERT INTO reservation_events
      (reservation_id, event_type, actor_id, old_during, new_during)
    VALUES
      (NEW.id, 'moved', actor, OLD.during, NEW.during);
  END IF;

  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_reservations_event ON reservations;
CREATE TRIGGER trg_reservations_event
AFTER INSERT OR UPDATE ON reservations
FOR EACH ROW EXECUTE FUNCTION log_reservation_event();

-- ------------------------------------------------------------
-- Notificaciones
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS notifications (
  id BIGSERIAL PRIMARY KEY,
  reservation_id BIGINT NOT NULL REFERENCES reservations(id) ON DELETE CASCADE,
  kind TEXT NOT NULL DEFAULT 'last_minute'
    CHECK (kind IN ('last_minute')),
  recipient TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending'
    CHECK (status IN ('pending', 'sent', 'failed')),
  sent_at TIMESTAMPTZ,
  detail TEXT,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  CONSTRAINT notifications_sent_consistency
    CHECK (status <> 'sent' OR sent_at IS NOT NULL),
  CONSTRAINT notifications_recipient_format
    CHECK (position('@' in recipient) > 1),
  CONSTRAINT notifications_unique_kind
    UNIQUE (reservation_id, kind)
);

CREATE INDEX IF NOT EXISTS idx_notifications_status
  ON notifications (status);

-- ------------------------------------------------------------
-- Intentos de login (rate limiting)
-- ------------------------------------------------------------
CREATE TABLE IF NOT EXISTS login_attempts (
  id BIGSERIAL PRIMARY KEY,
  email TEXT NOT NULL,
  ip TEXT NOT NULL,
  success BOOLEAN NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_login_attempts_email
  ON login_attempts (lower(email), created_at DESC);

CREATE INDEX IF NOT EXISTS idx_login_attempts_ip
  ON login_attempts (ip, created_at DESC);

-- ------------------------------------------------------------
-- Datos semilla: salas
-- ------------------------------------------------------------
INSERT INTO rooms
  (code, name, building, capacity, min_students,
   opens_at, closes_at, slot_minutes, max_hours)
VALUES
  ('LAB-101', 'Laboratorio de Redes',    'Bloque A', 15, 10, '06:00', '22:00', 120, 4),
  ('LAB-102', 'Laboratorio de Software', 'Bloque A', 20, 10, '06:00', '22:00', 120, 4),
  ('LAB-103', 'Laboratorio de Hardware', 'Bloque B', 30, 10, '06:00', '22:00', 120, 4)
ON CONFLICT (code) DO NOTHING;

-- Los usuarios demo NO van aquí con contraseñas en texto plano.
-- Se crean desde app/src/init_db.py con:
--   werkzeug.security.generate_password_hash(...)
--
-- Emails de demo:
--   admin@example.com
--   docente@example.com
--   estudiante@example.com

COMMIT;