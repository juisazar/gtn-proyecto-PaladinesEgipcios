# Entregable 16 — Concurrencia

## Estado

- Prueba local: **OK** (`concurrencia-local.txt`).
- Prueba contra ALB: **OK** (`concurrencia-alb.txt`).
- Suite automatizada actual: **39 pruebas OK**.
- Cierra HU-06 / issue #10.

## Resultado local

~~~text
Sala de prueba: LAB-CONC-145745-470 (id 409)
POST 1: 201
POST 2: 409
Conflicto: reservation_overlap
Reservas activas en la franja: 1
OK: concurrencia verificada
~~~

## Resultado contra el ALB

Ejecutado desde el entorno del entregable 14:

~~~text
Sala de prueba: LAB-CONC-033641-35161 (id 4)
Franja: 2026-12-08T08:00:00-05:00 -> 2026-12-08T10:00:00-05:00
POST 1: 201
POST 2: 409
Reserva creada: 1
Conflicto: reservation_overlap
Reservas activas en la franja: 1
OK: concurrencia verificada
~~~

La copia exacta está en `concurrencia-alb.txt`. El original se generó en
`evidencias/hito-3/entregable-14-computo/concurrencia-aws.txt`.

## Qué valida

- Dos `POST /api/reservations` simultáneos a la misma sala y franja.
- Exactamente un **201** y un **409** con `reservation_overlap`.
- Una sola reserva activa en la franja (`total = 1`).
- La garantía está en PostgreSQL (`no_overlap`), no en una validación previa de Python.

## Evidencia

| Archivo | Contenido |
|---|---|
| `concurrencia-local.txt` | Salida contra Docker local. |
| `concurrencia-sql.txt` | `count(*) = 1` de la corrida local. |
| `concurrencia-alb.txt` | Salida contra el ALB del entregable 14. |

## Cómo reproducir

Contra la app local:

~~~bash
cd app
docker compose up -d
cd ..
BASE_URL=http://localhost:8000 bash tests/concurrencia.sh
~~~

Contra el ALB:

~~~bash
BASE_URL=http://<alb-dns> bash tests/concurrencia.sh
~~~

Variables opcionales:

~~~text
ADMIN_EMAIL, ADMIN_PASSWORD
DOCENTE_EMAIL, DOCENTE_PASSWORD
~~~

## Notas

- El script crea una sala temporal `LAB-CONC-...` y deja la reserva para consultar el conteo.
- El stack del #14 se destruye al terminar cada sesión; la URL del ALB cambia.
- No se necesitan credenciales AWS para correr el script contra una URL ya desplegada.
