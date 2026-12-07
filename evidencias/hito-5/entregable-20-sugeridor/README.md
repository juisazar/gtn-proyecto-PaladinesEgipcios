# Entregable 20 — Sugeridor de sala

## Endpoint

```text
GET /api/rooms/suggest?start=...&end=...&attendees=12
Docente o admin
```

## Implementación

- `app/src/rooms.py`: endpoint `suggest_room`.
- Filtra salas activas donde `min_students <= attendees <= capacity`.
- Descarta salas fuera de horario, con franja desalineada o duración mayor a `max_hours`.
- Descarta salas con una reserva activa que se solape.
- Ordena por menor desperdicio (`capacity - attendees`) y desempata por carga del día.
- Devuelve máximo 3 sugerencias con `room`, `score` y `reason`.

## Evidencia

Consulta usada:

```http
GET /api/rooms/suggest?start=2026-12-06T08:00:00-05:00&end=2026-12-06T10:00:00-05:00&attendees=12
```

Resultado: `sugerencia-200.json`:

- LAB-101: score 3
- LAB-102: score 8
- LAB-103: score 18

Pruebas: `tests.txt` con **39 pruebas OK**.

## Cómo probar

Con la app local levantada:

```bash
curl "http://localhost:8000/api/rooms/suggest?start=2026-12-06T08:00:00-05:00&end=2026-12-06T10:00:00-05:00&attendees=12"
```

Requiere sesión de docente o admin; para una prueba rápida usa el cliente de pruebas o inicia sesión con las credenciales semilla.

## Notas

- No necesita AWS ni cambios de esquema.
- No crea reservas; solo propone.
- El Excel lo llama “HU-06”, pero en GitHub HU-06 es concurrencia (#10). Este entregable cierra el issue **#35** (“Reto extra - Sugeridor de sala”).
