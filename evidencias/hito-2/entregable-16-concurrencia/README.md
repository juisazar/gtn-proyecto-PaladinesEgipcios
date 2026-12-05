# Entregable 16 — concurrencia

## Estado

- Prueba local: **OK** (`concurrencia-local.txt`).
- Prueba contra ALB: **pendiente del entregable #14**.

## Qué valida

- Dos `POST /api/reservations` simultáneos a la misma sala y franja.
- Exactamente un **201** y un **409** con `reservation_overlap`.
- Una sola reserva activa en la franja (`total = 1`).

## Uso

Con la app local levantada:

```bash
cd app
docker compose up -d
cd ..
BASE_URL=http://localhost:8000 bash tests/concurrencia.sh
```

Cuando exista el ALB del #14:

```bash
BASE_URL=http://<alb-dns> bash tests/concurrencia.sh
```

Variables opcionales:

```text
ADMIN_EMAIL, ADMIN_PASSWORD
DOCENTE_EMAIL, DOCENTE_PASSWORD
```

## Evidencia

- `concurrencia-local.txt`: salida del script.
- `concurrencia-sql.txt`: `count(*) = 1` para la sala y franja de la corrida local.

Guardar la salida con:

```bash
BASE_URL=http://localhost:8000 bash tests/concurrencia.sh \
  | tee evidencias/hito-2/entregable-16-concurrencia/concurrencia-local.txt
```

El script crea una sala temporal `LAB-CONC-...` y deja la reserva para poder consultar el conteo. No borra la sala automáticamente.
