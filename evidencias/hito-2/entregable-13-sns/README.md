# Entregable 13 — Alerta SNS de última hora

## Estado

- Código mergeado en `main` mediante el PR #32.
- Suite automatizada: **33 pruebas OK** (`tests.txt`).
- **Verificado**: la notificación 89 quedó `sent` y el correo llegó a `mgalvist@unal.edu.co`.

## Evidencia

| Archivo | Contenido |
|---|---|
| `notificacion-sent.json` | Notificación 89, estado `sent`, MessageId y fechas. |
| `correo-recibido.png` | Captura del correo recibido. |
| `tests.txt` | Resultado de la suite. |

![Correo recibido](correo-recibido.png)

## Resultado de la prueba real

| Dato | Valor |
|---|---|
| Reserva | 301 |
| Sala | `LAB-SNS-50B972` |
| Notificación | 89 |
| Destinatario | `mgalvist@unal.edu.co` |
| Estado | `sent` |
| Enviada | 2026-12-05 15:49:06 -05 |
| MessageId | `a051d940-6ded-5e8f-a3e6-bace16e86400` |
| Remitente | `Reservas Labs <no-reply@sns.amazonaws.com>` |
| Asunto | `Reserva de última hora: LAB-SNS-50B972` |

El cuerpo del correo incluye sala, inicio, fin, docente, asistentes y propósito.

## Cómo se generó

Con credenciales temporales en `$HOME/.aws` y el ARN configurado en `app/.env`:

~~~bash
cd app
docker compose run --rm \
  -v "$PWD/../evidencias/hito-2/entregable-13-sns:/evidence" \
  -v "$HOME/.aws:/home/app/.aws:ro" \
  app python ../evidence/prueba_sns.py
~~~

El script creó la sala temporal, la reserva de última hora, publicó en SNS y escribió `notificacion-sent.json`.

## Notas

- No se guardaron credenciales AWS en `app/.env` ni en el repo.
- La suite de pruebas fuerza `SNS_TOPIC_ARN=""`, así que no envía correos reales.
- Las credenciales de AWS Academy son temporales.
