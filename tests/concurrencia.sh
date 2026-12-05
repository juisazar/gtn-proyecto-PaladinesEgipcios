#!/usr/bin/env bash
set -euo pipefail

BASE_URL="${BASE_URL:-http://localhost:8000}"
BASE_URL="${BASE_URL%/}"
ADMIN_EMAIL="${ADMIN_EMAIL:-admin@example.com}"
ADMIN_PASSWORD="${ADMIN_PASSWORD:-Admin1234!}"
DOCENTE_EMAIL="${DOCENTE_EMAIL:-docente@example.com}"
DOCENTE_PASSWORD="${DOCENTE_PASSWORD:-Docente1234!}"

TMP_DIR="$(mktemp -d)"
trap 'rm -rf "$TMP_DIR"' EXIT

say() { echo "$*"; }
die() { echo "ERROR: $*" >&2; exit 1; }

command -v curl >/dev/null 2>&1 || die "curl es requerido"
if command -v python >/dev/null 2>&1; then
  PYTHON=python
elif command -v python3 >/dev/null 2>&1; then
  PYTHON=python3
else
  die "python o python3 es requerido"
fi

json_get() {
  "$PYTHON" -c "import json,sys; data=json.load(sys.stdin); print($1)"
}

login() {
  local email="$1"
  local password="$2"
  local cookie="$3"
  local csrf
  local payload
  local response

  csrf=$(curl -fsS -c "$cookie" "$BASE_URL/api/auth/csrf" | json_get "data['csrf_token']") \
    || die "No se pudo obtener el token CSRF"

  payload=$(cat <<JSON
{"email":"$email","password":"$password"}
JSON
)
  response=$(curl -fsS -b "$cookie" -c "$cookie" \
    -H "Content-Type: application/json" \
    -H "X-CSRFToken: $csrf" \
    -d "$payload" \
    "$BASE_URL/api/auth/login") \
    || die "No se pudo iniciar sesión como $email"

  echo "$response" | json_get "data['csrf_token']"
}

read -r START END DATE < <("$PYTHON" - <<'PY'
from datetime import datetime, timedelta, timezone

now = datetime.now(timezone(timedelta(hours=-5)))
start = (now + timedelta(days=1)).replace(hour=8, minute=0, second=0, microsecond=0)
end = start + timedelta(hours=2)
print(start.isoformat(), end.isoformat(), start.date().isoformat())
PY
)
START="${START%$'\r'}"
END="${END%$'\r'}"
DATE="${DATE%$'\r'}"

ADMIN_COOKIE="$TMP_DIR/admin.cookies"
DOCENTE_COOKIE="$TMP_DIR/docente.cookies"
ADMIN_CSRF=$(login "$ADMIN_EMAIL" "$ADMIN_PASSWORD" "$ADMIN_COOKIE")
DOCENTE_CSRF=$(login "$DOCENTE_EMAIL" "$DOCENTE_PASSWORD" "$DOCENTE_COOKIE")

ROOM_CODE="LAB-CONC-$(date +%H%M%S)-$$"
ROOM_PAYLOAD=$(cat <<JSON
{"code":"$ROOM_CODE","name":"Sala concurrencia","building":"Bloque T","capacity":15,"min_students":10,"opens_at":"06:00","closes_at":"22:00","slot_minutes":120,"max_hours":4,"active":true}
JSON
)

ROOM_STATUS=$(curl -sS -o "$TMP_DIR/room.json" -w '%{http_code}' \
  -b "$ADMIN_COOKIE" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $ADMIN_CSRF" \
  -d "$ROOM_PAYLOAD" \
  "$BASE_URL/api/rooms")
[ "$ROOM_STATUS" = "201" ] || {
  cat "$TMP_DIR/room.json"
  die "No se pudo crear la sala de prueba ($ROOM_STATUS)"
}
ROOM_ID=$(json_get "data['id']" < "$TMP_DIR/room.json")

RESERVATION_PAYLOAD=$(cat <<JSON
{"room_id":$ROOM_ID,"start":"$START","end":"$END","attendees":12,"purpose":"Prueba de concurrencia"}
JSON
)

say "Sala de prueba: $ROOM_CODE (id $ROOM_ID)"
say "Franja: $START -> $END"

curl -sS -o "$TMP_DIR/r1.json" -w '%{http_code}' \
  -b "$DOCENTE_COOKIE" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $DOCENTE_CSRF" \
  -d "$RESERVATION_PAYLOAD" \
  "$BASE_URL/api/reservations" > "$TMP_DIR/r1.code" &
P1=$!

curl -sS -o "$TMP_DIR/r2.json" -w '%{http_code}' \
  -b "$DOCENTE_COOKIE" \
  -H "Content-Type: application/json" \
  -H "X-CSRFToken: $DOCENTE_CSRF" \
  -d "$RESERVATION_PAYLOAD" \
  "$BASE_URL/api/reservations" > "$TMP_DIR/r2.code" &
P2=$!

wait "$P1" || true
wait "$P2" || true

C1=$(cat "$TMP_DIR/r1.code")
C2=$(cat "$TMP_DIR/r2.code")
say "POST 1: $C1"
say "POST 2: $C2"

if [ "$C1" = "201" ] && [ "$C2" = "409" ]; then
  CREATED="$TMP_DIR/r1.json"
  CONFLICT="$TMP_DIR/r2.json"
elif [ "$C1" = "409" ] && [ "$C2" = "201" ]; then
  CREATED="$TMP_DIR/r2.json"
  CONFLICT="$TMP_DIR/r1.json"
else
  echo "Respuesta 1:"
  cat "$TMP_DIR/r1.json"
  echo
  echo "Respuesta 2:"
  cat "$TMP_DIR/r2.json"
  die "Se esperaban exactamente un 201 y un 409"
fi

CONFLICT_CODE=$(json_get "data['error']['code']" < "$CONFLICT")
[ "$CONFLICT_CODE" = "reservation_overlap" ] \
  || die "Código de conflicto inesperado: $CONFLICT_CODE"
RESERVATION_ID=$(json_get "data['id']" < "$CREATED")

COUNT_STATUS=$(curl -sS -o "$TMP_DIR/count.json" -w '%{http_code}' \
  -b "$ADMIN_COOKIE" \
  "$BASE_URL/api/reservations?scope=all&status=active&room_id=$ROOM_ID&from=$DATE&to=$DATE")
[ "$COUNT_STATUS" = "200" ] || {
  cat "$TMP_DIR/count.json"
  die "No se pudo consultar el conteo ($COUNT_STATUS)"
}
TOTAL=$(json_get "data['total']" < "$TMP_DIR/count.json")
[ "$TOTAL" = "1" ] || die "Se esperaba 1 reserva activa, hay $TOTAL"

say "Reserva creada: $RESERVATION_ID"
say "Conflicto: $CONFLICT_CODE"
say "Reservas activas en la franja: $TOTAL"
say "OK: concurrencia verificada"
