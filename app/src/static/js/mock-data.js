/* ============================================================
 * Datos falsos del prototipo (entregable #6)
 *
 * Las formas imitan las respuestas reales documentadas en
 * docs/api.md (§4 modelos, §5.4 disponibilidad). El día que se
 * conecte la API (entregable #15) basta con reemplazar este
 * archivo por llamadas fetch con el mismo contrato.
 * ============================================================ */
(function () {
  "use strict";

  const OFFSET = "-05:00";

  const pad = (value) => String(value).padStart(2, "0");

  function todayInBogota() {
    const formatted = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Bogota",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date());

    const [year, month, day] = formatted.split("-").map(Number);
    return { year, month, day };
  }

  function addDays(base, days) {
    const date = new Date(base.year, base.month - 1, base.day + days, 12);
    return {
      year: date.getFullYear(),
      month: date.getMonth() + 1,
      day: date.getDate(),
    };
  }

  function isoAt(date, time) {
    return `${date.year}-${pad(date.month)}-${pad(date.day)}T${time}:00${OFFSET}`;
  }

  const today = todayInBogota();
  const weekday = new Date(today.year, today.month - 1, today.day, 12).getDay();
  const mondayOffset = weekday === 0 ? -6 : 1 - weekday;
  const monday = addDays(today, mondayOffset);

  const rooms = [
    {
      id: 1,
      code: "LAB-101",
      name: "Laboratorio de Redes",
      building: "Bloque A",
      capacity: 15,
      min_students: 10,
      opens_at: "06:00",
      closes_at: "22:00",
      slot_minutes: 120,
      max_hours: 4,
      active: true,
    },
    {
      id: 2,
      code: "LAB-102",
      name: "Laboratorio de Software",
      building: "Bloque A",
      capacity: 20,
      min_students: 10,
      opens_at: "06:00",
      closes_at: "22:00",
      slot_minutes: 120,
      max_hours: 4,
      active: true,
    },
    {
      id: 3,
      code: "LAB-103",
      name: "Laboratorio de Hardware",
      building: "Bloque B",
      capacity: 30,
      min_students: 10,
      opens_at: "06:00",
      closes_at: "22:00",
      slot_minutes: 120,
      max_hours: 4,
      active: true,
    },
  ];

  const users = {
    docente: {
      id: 2,
      email: "docente@example.com",
      full_name: "Samuel Gómez Giraldo",
      role: "docente",
    },
    admin: {
      id: 1,
      email: "admin@example.com",
      full_name: "Administrador de laboratorios",
      role: "admin",
    },
    estudiante: {
      id: 3,
      email: "estudiante@example.com",
      full_name: "Estudiante de prueba",
      role: "estudiante",
    },
  };

  const otroDocente = {
    id: 7,
    email: "diana.ospina@example.com",
    full_name: "Diana Ospina",
    role: "docente",
  };

  function roomRef(room) {
    return {
      id: room.id,
      code: room.code,
      name: room.name,
      building: room.building,
      capacity: room.capacity,
    };
  }

  let nextId = 40;

  function reservation({ dayOffset, time, durationHours = 2, roomId, requester, attendees, purpose }) {
    const room = rooms.find((item) => item.id === roomId);
    const start = isoAt(addDays(monday, dayOffset), time);
    const startMinutes = Number(time.slice(0, 2)) * 60 + Number(time.slice(3, 5));
    const endMinutes = startMinutes + durationHours * 60;
    const end = `${start.slice(0, 11)}${pad(Math.floor(endMinutes / 60))}:${pad(endMinutes % 60)}:00${OFFSET}`;

    return {
      id: nextId++,
      room: roomRef(room),
      requester,
      start,
      end,
      attendees,
      purpose,
      status: "active",
      created_at: `${addDays(monday, dayOffset - 1).year}-${pad(addDays(monday, dayOffset - 1).month)}-${pad(addDays(monday, dayOffset - 1).day)}T09:15:00${OFFSET}`,
      updated_at: `${addDays(monday, dayOffset - 1).year}-${pad(addDays(monday, dayOffset - 1).month)}-${pad(addDays(monday, dayOffset - 1).day)}T09:15:00${OFFSET}`,
      cancelled_at: null,
      cancel_reason: null,
      can_cancel: true,
      can_move: true,
    };
  }

  const reservations = [
    reservation({
      dayOffset: 0,
      time: "08:00",
      roomId: 1,
      requester: users.admin,
      attendees: 14,
      purpose: "Inducción a la red del laboratorio",
    }),
    reservation({
      dayOffset: 0,
      time: "14:00",
      roomId: 2,
      requester: users.docente,
      attendees: 18,
      purpose: "Taller de programación",
    }),
    reservation({
      dayOffset: 1,
      time: "06:00",
      roomId: 3,
      requester: users.admin,
      attendees: 25,
      purpose: "Mantenimiento de equipos",
    }),
    reservation({
      dayOffset: 1,
      time: "10:00",
      roomId: 1,
      requester: otroDocente,
      attendees: 12,
      purpose: "Práctica de subnetting",
    }),
    reservation({
      dayOffset: 2,
      time: "14:00",
      roomId: 1,
      requester: users.docente,
      attendees: 12,
      purpose: "Práctica de redes",
    }),
    reservation({
      dayOffset: 3,
      time: "08:00",
      roomId: 2,
      requester: otroDocente,
      attendees: 20,
      purpose: "Laboratorio de estructuras de datos",
    }),
    reservation({
      dayOffset: 3,
      time: "16:00",
      roomId: 3,
      requester: users.admin,
      attendees: 22,
      purpose: "Montaje de maquetas",
    }),
    reservation({
      dayOffset: 4,
      time: "10:00",
      roomId: 1,
      requester: users.docente,
      attendees: 15,
      purpose: "Sustentación de proyecto",
    }),
    reservation({
      dayOffset: 7,
      time: "08:00",
      roomId: 2,
      requester: users.docente,
      attendees: 16,
      purpose: "Clase de algoritmos",
    }),
    reservation({
      dayOffset: 8,
      time: "14:00",
      roomId: 3,
      requester: otroDocente,
      attendees: 28,
      purpose: "Práctica de electrónica",
    }),
    reservation({
      dayOffset: 9,
      time: "06:00",
      roomId: 1,
      requester: users.admin,
      attendees: 10,
      purpose: "Revisión de cableado",
    }),
  ];

  window.MOCK_DATA = {
    timezone: "America/Bogota",
    today,
    weekStart: monday,
    rooms,
    users,
    reservations,
  };
})();
