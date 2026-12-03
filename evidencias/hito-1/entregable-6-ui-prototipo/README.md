# Entregable 6 — Prototipo de la interfaz

*Integrante:* Samuel Gómez Giraldo
*Proyecto:* 09 — Reservas de laboratorios
*Dependencia:* entregable #3 (`docs/api.md` y `app/.env.example`), ya mergeado en `main`.
*Criterio de cierre:* la grilla semanal y el formulario se ven en el navegador.

## Alcance

Prototipo estático en `app/src/static/` con **datos falsos**. No hace llamadas a
la API: todo el estado vive en memoria y se reinicia al recargar la página.

| Archivo | Contenido |
|---|---|
| `app/src/static/index.html` | Estructura de la vista (grilla, formulario y lista de reservas). |
| `app/src/static/css/styles.css` | Estilos propios, sin CDN ni dependencias externas. |
| `app/src/static/js/mock-data.js` | Salas, usuarios y reservas falsas con las formas de `docs/api.md`. |
| `app/src/static/js/app.js` | Render de la grilla, formulario, validaciones y acciones. |
| `app/src/app.py` | Ruta `GET /` que redirige al prototipo estático. |

## Qué se puede probar

- **Grilla semanal** por sala: 7 días × 8 franjas de 2 h (06:00–22:00), con
  estados `libre` / `ocupada`, navegación entre semanas y filtros por edificio y
  capacidad.
- **Formulario de reserva** con las reglas del contrato:
  - mínimo y máximo de asistentes (`422 attendees_below_minimum` /
    `attendees_above_capacity`);
  - horario de la sala y alineación de franjas (`outside_opening_hours`,
    `slot_misaligned`);
  - duración máxima de 4 h (`duration_exceeds_max`);
  - fechas pasadas (`reservation_in_past`);
  - choque con otra reserva activa (`409 reservation_overlap`).
- **Mis reservas**: mover (conserva el ID) y cancelar; la franja se libera al
  cancelar. Las reservas pasadas o fuera del plazo de 2 h no se pueden editar.
- **Roles de prueba**: docente (reserva), administrador (ve todo) y estudiante
  (solo consulta). El selector está en la barra superior.
- **Diseño responsive** y navegación por teclado (las franjas son botones).

## Cómo abrirlo

Con Docker (igual que el resto de la app):

```bash
cd app
docker compose up --build
```

Luego abrir `http://localhost:8000/`. La ruta `/` redirige a
`/static/index.html`.

También se puede abrir el archivo directamente en el navegador para revisar el
prototipo sin levantar Flask:

```text
app/src/static/index.html
```

## Verificación realizada

- La página carga sin errores de consola.
- Grilla: 3 salas, 56 franjas por sala, 8 filas y 7 columnas; los estados
  `libre` / `ocupada` coinciden con las reservas falsas.
- Formulario: se probaron los casos `422 attendees_below_minimum`,
  `409 reservation_overlap` y `201` de creación.
- Acciones: mover conserva el ID y libera la franja anterior; cancelar deja la
  reserva en estado `cancelled` y libera la franja.
- Roles: docente ve sus reservas, administrador ve las de todos y estudiante
  solo consulta (formulario deshabilitado).
- Filtros: `Bloque B` deja solo `LAB-103`; capacidad mínima 25 también deja solo
  `LAB-103`.

## Evidencias

- `entregable-6-vista-general.jpeg`: grilla semanal, formulario y lista de
  reservas.
- `entregable-6-error-422.jpeg`: validación de mínimo de asistentes.
- `entregable-6-error-409.jpeg`: conflicto de solapamiento.

## Conexión con el entregable #15

`js/mock-data.js` concentra los datos falsos y `js/app.js` consume las mismas
formas que documenta `docs/api.md` (`Room`, `Reservation`, disponibilidad por
`days[].slots[]`). Para conectar la API real basta con reemplazar el acceso a
`window.MOCK_DATA` por `fetch` a `/api/rooms`, `/api/availability` y
`/api/reservations`, manteniendo el render y las validaciones del cliente como
respaldo de la validación del servidor.
