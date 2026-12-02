# Entregable 9 — mover, cancelar y disponibilidad

## Alcance

- `PATCH /api/reservations/{id}/cancel`
- `PATCH /api/reservations/{id}/move`
- `GET /api/availability`

## Validación

Suite completa: **27 pruebas OK** (`tests.txt`). Cubre permisos, plazo de
cancelación y movimiento, auditoría, conflictos, privacidad y los filtros/rango
de disponibilidad.

Respuestas reales capturadas contra la API:

- `cancelar-200.json`: cancelación propia con estado `cancelled`.
- `mover-200.json`: movimiento exitoso conservando el ID.
- `mover-choque-409.json`: destino ocupado, `reservation_overlap`.
- `disponibilidad-200.json`: grilla con franjas `free` y `occupied`, sin datos personales.
- `ejecucion.txt`: resumen de códigos HTTP obtenidos.

## Comandos

```powershell
cd app
docker compose up -d --build
docker compose exec -T app python init_db.py
docker compose run --rm -v "${PWD}/tests:/app/tests:ro" app sh -c "python -m unittest discover -s tests -v"
```
