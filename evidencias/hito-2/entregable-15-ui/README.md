# Entregable 15 — Interfaz conectada a la API real

*Integrante:* Samuel Gómez Giraldo
*Proyecto:* 09 — Reservas de laboratorios
*Dependencias:* #9 (API, mergeado) y #14 (EC2 + ALB, mergeado en el PR #38).

**Estado:** Verificado en AWS el **2026-12-10** sobre la URL del ALB.

## Qué cambió

La interfaz de `app/src/static/` dejó de usar datos falsos y ahora consume la API
real:

- **Sesión real:** login contra `POST /api/auth/login`, restauración con
  `GET /api/auth/me` y cierre con `POST /api/auth/logout`.
- **CSRF:** token de `GET /api/auth/csrf`, enviado como `X-CSRFToken` en
  `POST` y `PATCH`. Si el token expira, se renueva y se reintenta una vez.
- **Salas y disponibilidad:** `GET /api/rooms` y
  `GET /api/availability?from&to&building&min_capacity`.
- **Reservas:** `GET /api/reservations?status=all&scope=own|all`,
  `POST /api/reservations`, `PATCH /api/reservations/{id}/move` y
  `PATCH /api/reservations/{id}/cancel`.
- **Roles reales:** docente reserva y ve sus reservas; administrador ve todas;
  estudiante solo consulta disponibilidad.
- **Errores del servidor:** se muestra el envelope
  `{ "error": { "code", "message", "details" } }` con el código HTTP real
  (401, 403, 409, 422, etc.).
- **Datos falsos eliminados:** se borró `js/mock-data.js`.

## Archivos

| Archivo | Cambio |
|---|---|
| `app/src/static/index.html` | Vista de login, sesión, botón de cierre y estructura conectada a la API. |
| `app/src/static/js/app.js` | Cliente HTTP, CSRF, carga de datos, render y acciones reales. |
| `app/src/static/css/styles.css` | Estilos de login, sesión, barra de carga y estados. |
| `app/src/static/js/mock-data.js` | Eliminado. |

## Cómo probarlo en local

```bash
cd app
docker compose up --build
docker compose exec app python init_db.py
```

Abrir `http://localhost:8000/` y usar los usuarios semilla:

| Rol | Correo | Contraseña |
|---|---|---|
| Docente | `docente@example.com` | `Docente1234!` |
| Administrador | `admin@example.com` | `Admin1234!` |
| Estudiante | `estudiante@example.com` | `Estudiante1234!` |

Flujo mínimo:

1. Entrar como docente.
2. Crear una reserva en una franja libre.
3. Moverla a otra franja.
4. Cancelarla y comprobar que la franja se libera.
5. Repetir el login como estudiante (solo consulta) y como administrador
   (ve todas las reservas).

## Cómo probarlo en AWS (evidencia final del entregable)

1. Desplegar `iac/main.yaml` y esperar el Output `UrlApp`.
2. Entrar a la URL del ALB.
3. Leer las credenciales demo en la EC2:

```bash
ssh -i <llave> ec2-user@<ip-publica>
cat ~/credenciales-demo.txt
```

4. Capturar desde la URL del ALB:
   - login,
   - reserva creada (201),
   - reserva movida (200),
   - reserva cancelada (200) y franja liberada.

> El stack se destruye al terminar cada sesión, por eso la URL cambia. La
> evidencia debe capturarse en la misma sesión del despliegue.

## Verificación realizada

- [x] La interfaz carga desde Flask en `/` → `/static/index.html` y sirve
      `app.js` y `styles.css` con 200.
- [x] Login real con CSRF, restauración de sesión y logout.
- [x] Crear reserva contra la app Flask real: `201`, la grilla y la lista se
      actualizan.
- [x] Mover reserva: `200`, conserva el ID y libera la franja anterior.
- [x] Cancelar reserva: `200`, estado `cancelled` y franja libre.
- [x] Error real `422 attendees_below_minimum` mostrado con su `error.code` y
      detalles.
- [x] `409 reservation_overlap` probado con un servidor de contrato: el
      PostgreSQL embebido usado para la prueba no trae `btree_gist`, así que se
      omitió solo esa constraint en el entorno de prueba. La base de AWS sí la
      tiene y el #14 ya demostró el 409.
- [x] Roles docente, administrador y estudiante.
- [x] Filtros por edificio/capacidad y navegación semanal.
- [x] Sin errores de JavaScript en la consola.
- [x] Lighthouse: 100 en accesibilidad, buenas prácticas y SEO, tanto en el
      login como en la aplicación.

> La app Flask y el esquema del repo no se modificaron para la prueba. El
> PostgreSQL embebido (`pgserver`) se usó solo como entorno local porque no hay
> Docker/Postgres instalados en esta máquina.

## Verificación en AWS

**Stack:** `gtn-paladines-egipcios`
**URL usada:** `http://gtn-paladines-egipcios-alb-194584521.us-east-1.elb.amazonaws.com`
**Fecha:** 2026-12-10

La URL del ALB se muestra en las capturas de login y de creación. La misma
sesión se usó para crear, mover y cancelar la reserva.

### Evidencia

| Archivo | Flujo |
|---|---|
| `e15-login-alb.png` | Login contra la API real desde el ALB. |
| `e15-crear-alb.png` | Reserva creada (201) y grilla actualizada. |
| `e15-mover-alb.png` | Reserva movida (200), conserva el ID. |
| `e15-cancelar-alb.png` | Confirmación de cancelación con motivo. |
| `e15-cancelada-alb.png` | Reserva en estado CANCELADA y franja liberada. |

![Login en el ALB](e15-login-alb.png)
![Reserva creada](e15-crear-alb.png)
![Reserva movida](e15-mover-alb.png)
![Cancelación](e15-cancelar-alb.png)
![Reserva cancelada](e15-cancelada-alb.png)

### Observaciones

- El flujo se ejecutó contra el ALB, no contra `localhost`.
- Las credenciales demo se obtuvieron de `/home/ec2-user/credenciales-demo.txt`
  en la EC2 del stack.
- El stack se destruye al terminar la sesión; la URL cambia al recrearlo.
- No se modificó código de la aplicación para tomar la evidencia.

### PR

- Código de la interfaz: PR **#41**, mergeado.
- Esta rama agrega únicamente la evidencia AWS del #15.
