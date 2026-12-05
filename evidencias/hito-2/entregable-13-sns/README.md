# Entregable 13 — Alerta SNS de última hora

## Implementación

- `app/src/notifications.py`: registra la notificación en `notifications` y publica en SNS.
- `POST /api/reservations` y `PATCH /api/reservations/{id}/move` llaman a `notify_last_minute`.
- `GET /api/admin/notifications`: consulta paginada para administradores.
- Configuración: `LAST_MINUTE_HOURS=24`, `SNS_TOPIC_ARN`, `ALERT_EMAIL`, `AWS_REGION`.

## Estado de la validación

- Suite automatizada: **33 pruebas OK** (`tests.txt`).
- La prueba real del correo está pendiente de ejecutarse con credenciales AWS y el ARN del tema configurado en `app/.env`.

## Cómo generar la evidencia real

1. En `app/.env`:
   ```env
   AWS_REGION=us-east-1
   SNS_TOPIC_ARN=arn:aws:sns:us-east-1:...:gtn-paladines-egipcios-alertas
   ALERT_EMAIL=tu-correo@dominio.com
   LAST_MINUTE_HOURS=24
   ```
2. Reconstruir el contenedor:
   ```bash
   cd app
   docker compose up -d --build
   ```
3. Crear una reserva con inicio dentro de las próximas 24 horas. También puedes usar el script de prueba:
   ```bash
   docker compose run --rm \
     -v "${PWD}/../evidencias/hito-2/entregable-13-sns:/evidence" \
     -v "$HOME/.aws:/home/app/.aws:ro" \
     app python ../evidence/prueba_sns.py
   ```
   El script crea una sala temporal, una reserva de última hora y escribe `notificacion-sent.json` solo si SNS responde `sent`.
   Usa la ruta relativa `../evidence/...` para evitar que Git Bash convierta `/evidence` a una ruta de Windows.
4. Verificar el correo recibido y la notificación:
   ```bash
   curl -b cookies.txt http://localhost:8000/api/admin/notifications
   ```
5. Guardar en esta carpeta:
   - `correo-recibido.png`
   - `notificacion-sent.json`

## Notas

- Una consulta a `notifications` con 0 filas es normal hasta que se cree la primera reserva de última hora.
- El contenedor local necesita credenciales AWS para publicar. Monta `~/.aws` o usa variables temporales; no las pongas en `.env` ni en el repo.
- Después de cambiar `.env`, recrea el contenedor:
  ```bash
  docker compose up -d --force-recreate app
  ```
- La suite de pruebas fuerza `SNS_TOPIC_ARN=""`, así que no envía correos reales.
