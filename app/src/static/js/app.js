/* ============================================================
 * Prototipo de la interfaz — entregable #6
 *
 * Todo el estado vive en memoria (datos falsos). Las validaciones
 * imitan las reglas de docs/api.md: 400 para requests inválidos,
 * 422 para reglas de negocio y 409 para solapamientos.
 * ============================================================ */
(function () {
  "use strict";

  const data = window.MOCK_DATA;
  if (!data) {
    console.error("No se encontró mock-data.js");
    return;
  }

  const OFFSET = "-05:00";
  const DAY_NAMES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
  const MONTHS = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
  ];
  const CANCEL_DEADLINE_HOURS = 2;

  const state = {
    role: "docente",
    roomId: data.rooms[0].id,
    weekStart: null,
    mode: "create",
    movingId: null,
    filters: { building: "", minCapacity: 0 },
  };

  const el = (id) => document.getElementById(id);

  const dom = {
    roleSelect: el("role-select"),
    userName: el("user-name"),
    userAvatar: el("user-avatar"),
    weekLabel: el("week-label"),
    prevWeek: el("prev-week"),
    nextWeek: el("next-week"),
    thisWeek: el("this-week"),
    filterBuilding: el("filter-building"),
    filterCapacity: el("filter-capacity"),
    roomTabs: el("room-tabs"),
    roomChip: el("room-chip"),
    roomHint: el("room-hint"),
    freeCount: el("free-count"),
    weekGrid: el("week-grid"),
    form: el("reservation-form"),
    formTitle: el("form-title"),
    formSubtitle: el("form-subtitle"),
    roleNotice: el("role-notice"),
    roomSelect: el("room-select"),
    dateInput: el("date-input"),
    startSelect: el("start-select"),
    endSelect: el("end-select"),
    attendeesInput: el("attendees-input"),
    purposeInput: el("purpose-input"),
    submitBtn: el("submit-btn"),
    exitMove: el("exit-move"),
    formFeedback: el("form-feedback"),
    attendeesHelp: el("attendees-help"),
    roomHelp: el("room-help"),
    resCount: el("res-count"),
    listTitleText: el("list-title-text"),
    listSubtitle: el("list-subtitle"),
    reservationList: el("reservation-list"),
    toast: el("toast"),
  };

  const pad = (value) => String(value).padStart(2, "0");

  /* ---------------------------------------------------------- *
   * Fechas (siempre en horario de Bogotá)
   * ---------------------------------------------------------- */

  function bogotaParts(date = new Date()) {
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Bogota",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hourCycle: "h23",
    }).formatToParts(date);

    const get = (type) => Number(parts.find((part) => part.type === type).value);
    return {
      year: get("year"),
      month: get("month"),
      day: get("day"),
      hour: get("hour"),
      minute: get("minute"),
      second: get("second"),
    };
  }

  function dateAt(parts) {
    return new Date(parts.year, parts.month - 1, parts.day, 12);
  }

  function addDays(parts, days) {
    const date = dateAt(parts);
    date.setDate(date.getDate() + days);
    return {
      year: date.getFullYear(),
      month: date.getMonth() + 1,
      day: date.getDate(),
    };
  }

  function mondayOf(parts) {
    const weekday = dateAt(parts).getDay();
    return addDays(parts, weekday === 0 ? -6 : 1 - weekday);
  }

  function dateIso(parts) {
    return `${parts.year}-${pad(parts.month)}-${pad(parts.day)}`;
  }

  function partsFromIso(iso) {
    return {
      year: Number(iso.slice(0, 4)),
      month: Number(iso.slice(5, 7)),
      day: Number(iso.slice(8, 10)),
    };
  }

  function isoAt(parts, totalMinutes) {
    const hours = Math.floor(totalMinutes / 60);
    const minutes = totalMinutes % 60;
    return `${dateIso(parts)}T${pad(hours)}:${pad(minutes)}:00${OFFSET}`;
  }

  function parseTime(value) {
    return Number(value.slice(0, 2)) * 60 + Number(value.slice(3, 5));
  }

  function timeFromMinutes(totalMinutes) {
    return `${pad(Math.floor(totalMinutes / 60))}:${pad(totalMinutes % 60)}`;
  }

  function minutesOfDay(iso) {
    return Number(iso.slice(11, 13)) * 60 + Number(iso.slice(14, 16));
  }

  function nowIso() {
    const parts = bogotaParts();
    return `${dateIso(parts)}T${pad(parts.hour)}:${pad(parts.minute)}:${pad(parts.second)}${OFFSET}`;
  }

  function overlaps(startA, endA, startB, endB) {
    return startA < endB && endA > startB;
  }

  function isSameDay(a, b) {
    return a.year === b.year && a.month === b.month && a.day === b.day;
  }

  function fmtReservationDate(iso) {
    const parts = partsFromIso(iso);
    const weekday = dateAt(parts).getDay();
    const names = ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"];
    return `${names[weekday]} ${pad(parts.day)} ${MONTHS[parts.month - 1]}`;
  }

  function fmtWeekRange(start) {
    const end = addDays(start, 6);
    if (start.month === end.month) {
      return `Semana del ${start.day} al ${end.day} de ${MONTHS[start.month - 1]} de ${start.year}`;
    }
    return `Semana del ${start.day} ${MONTHS[start.month - 1]} al ${end.day} ${MONTHS[end.month - 1]} de ${end.year}`;
  }

  /* ---------------------------------------------------------- *
   * Estado derivado
   * ---------------------------------------------------------- */

  function currentUser() {
    return data.users[state.role];
  }

  function visibleRooms() {
    return data.rooms.filter((room) => {
      const matchesBuilding =
        !state.filters.building || room.building === state.filters.building;
      const matchesCapacity = room.capacity >= state.filters.minCapacity;
      return room.active && matchesBuilding && matchesCapacity;
    });
  }

  function currentRoom() {
    const visible = visibleRooms();
    return (
      data.rooms.find((room) => room.id === state.roomId) ||
      visible[0] ||
      data.rooms[0]
    );
  }

  function canManage(reservation) {
    if (reservation.status !== "active") return false;
    if (state.role === "admin") return true;
    if (reservation.requester.email !== currentUser().email) return false;
    const deadline = Date.now() + CANCEL_DEADLINE_HOURS * 60 * 60 * 1000;
    return new Date(reservation.start).getTime() >= deadline;
  }

  function visibleReservations() {
    if (state.role === "estudiante") return [];
    const user = currentUser();
    const items = data.reservations.filter(
      (reservation) =>
        state.role === "admin" || reservation.requester.email === user.email,
    );

    return items.sort((a, b) => {
      if (a.status !== b.status) return a.status === "active" ? -1 : 1;
      return new Date(a.start).getTime() - new Date(b.start).getTime();
    });
  }

  function availabilityFor(room) {
    const days = [];
    const open = parseTime(room.opens_at);
    const close = parseTime(room.closes_at);
    const step = room.slot_minutes;

    for (let index = 0; index < 7; index += 1) {
      const parts = addDays(state.weekStart, index);
      const slots = [];

      for (let minutes = open; minutes + step <= close; minutes += step) {
        const start = isoAt(parts, minutes);
        const end = isoAt(parts, minutes + step);
        const startMs = new Date(start).getTime();
        const endMs = new Date(end).getTime();

        const occupied = data.reservations.some(
          (reservation) =>
            reservation.status === "active" &&
            reservation.room.id === room.id &&
            overlaps(
              startMs,
              endMs,
              new Date(reservation.start).getTime(),
              new Date(reservation.end).getTime(),
            ),
        );

        slots.push({
          start,
          end,
          status: occupied ? "occupied" : "free",
        });
      }

      days.push({ dateIso: dateIso(parts), parts, slots });
    }

    return days;
  }

  /* ---------------------------------------------------------- *
   * Render
   * ---------------------------------------------------------- */

  function render() {
    renderUser();
    renderWeekLabel();
    renderRoomTabs();
    renderGrid();
    renderList();
    syncFormRoom();
    updateFormModeUI();
  }

  function renderUser() {
    const user = currentUser();
    dom.userName.textContent = user.full_name;
    dom.userAvatar.textContent = initials(user.full_name);
    dom.roleNotice.hidden = state.role !== "estudiante";
  }

  function initials(name) {
    return name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");
  }

  function renderWeekLabel() {
    dom.weekLabel.textContent = fmtWeekRange(state.weekStart);
  }

  function renderRoomTabs() {
    const rooms = visibleRooms();
    dom.roomTabs.innerHTML = "";

    if (!rooms.length) {
      const empty = document.createElement("p");
      empty.className = "empty-inline";
      empty.textContent = "Ninguna sala cumple los filtros.";
      dom.roomTabs.appendChild(empty);
      return;
    }

    rooms.forEach((room) => {
      const button = document.createElement("button");
      button.type = "button";
      button.className = "room-tab" + (room.id === state.roomId ? " active" : "");
      button.setAttribute("aria-pressed", String(room.id === state.roomId));
      button.innerHTML = `<strong>${room.code}</strong><span>${room.capacity} puestos</span>`;
      button.addEventListener("click", () => {
        if (state.mode === "move" && room.id !== state.roomId) {
          showToast(
            "Estás moviendo una reserva: la sala no cambia. Usa «Salir de edición» para explorar otra sala.",
            "warn",
          );
          return;
        }
        state.roomId = room.id;
        render();
      });
      dom.roomTabs.appendChild(button);
    });
  }

  function renderGrid() {
    const room = currentRoom();
    const table = dom.weekGrid;
    table.innerHTML = "";

    dom.roomChip.textContent = `${room.code} · ${room.name}`;
    dom.roomHint.textContent = `${room.building} · ${room.capacity} puestos · mínimo ${room.min_students} · ${room.opens_at}–${room.closes_at}`;

    if (!visibleRooms().length) {
      dom.freeCount.textContent = "";
      const tbody = document.createElement("tbody");
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.className = "grid-empty";
      cell.colSpan = 8;
      cell.textContent = "No hay salas que cumplan los filtros.";
      row.appendChild(cell);
      tbody.appendChild(row);
      table.appendChild(tbody);
      return;
    }

    const days = availabilityFor(room);
    const totalSlots = days.reduce((total, day) => total + day.slots.length, 0);
    const freeSlots = days.reduce(
      (total, day) =>
        total + day.slots.filter((slot) => slot.status === "free").length,
      0,
    );
    dom.freeCount.textContent = `${freeSlots} de ${totalSlots} franjas libres`;

    const thead = document.createElement("thead");
    const headRow = document.createElement("tr");
    const corner = document.createElement("th");
    corner.scope = "col";
    corner.className = "time-col";
    corner.textContent = "Hora";
    headRow.appendChild(corner);

    days.forEach((day, index) => {
      const th = document.createElement("th");
      th.scope = "col";
      th.className =
        "day-col" + (isSameDay(day.parts, data.today) ? " is-today" : "");
      th.innerHTML = `<span class="day-name">${DAY_NAMES[index]}</span><span class="day-number">${pad(day.parts.day)}</span>`;
      headRow.appendChild(th);
    });

    thead.appendChild(headRow);
    table.appendChild(thead);

    const tbody = document.createElement("tbody");
    const slotCount = days[0].slots.length;

    for (let slotIndex = 0; slotIndex < slotCount; slotIndex += 1) {
      const row = document.createElement("tr");
      const timeCell = document.createElement("th");
      timeCell.scope = "row";
      timeCell.className = "time-col";
      timeCell.textContent = `${days[0].slots[slotIndex].start.slice(11, 16)} – ${days[0].slots[slotIndex].end.slice(11, 16)}`;
      row.appendChild(timeCell);

      days.forEach((day, dayIndex) => {
        const slot = day.slots[slotIndex];
        const cell = document.createElement("td");
        const button = document.createElement("button");
        const label = `${DAY_NAMES[dayIndex]} ${day.parts.day}: ${slot.start.slice(11, 16)} a ${slot.end.slice(11, 16)}`;
        const isFree = slot.status === "free";

        button.type = "button";
        button.className = `slot slot-${slot.status}`;
        button.setAttribute("aria-label", `${label}, ${isFree ? "libre" : "ocupada"}`);
        button.title = isFree
          ? `${label} · Libre`
          : `${label} · Ocupada (la API respondería 409)`;
        button.innerHTML =
          '<span class="slot-dot" aria-hidden="true"></span>' +
          `<span class="slot-text">${isFree ? "Libre" : "Ocupada"}</span>`;

        button.addEventListener("click", () => {
          if (isFree) {
            fillFromSlot(day.dateIso, slot.start.slice(11, 16), slot.end.slice(11, 16));
          } else {
            showToast(
              "Franja ocupada: la API respondería 409 reservation_overlap.",
              "warn",
            );
          }
        });

        cell.appendChild(button);
        row.appendChild(cell);
      });

      tbody.appendChild(row);
    }

    table.appendChild(tbody);
  }

  function renderList() {
    const items = visibleReservations();
    const active = items.filter((item) => item.status === "active").length;

    dom.resCount.textContent = String(active);
    dom.listTitleText.textContent =
      state.role === "admin" ? "Reservas del sistema" : "Mis reservas";

    if (state.role === "estudiante") {
      dom.listSubtitle.textContent =
        "Los estudiantes solo consultan la disponibilidad.";
    } else if (state.role === "admin") {
      dom.listSubtitle.textContent =
        "Como administrador ves las reservas de todos los docentes.";
    } else {
      dom.listSubtitle.textContent = "Tus reservas activas y canceladas.";
    }

    dom.reservationList.innerHTML = "";

    if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent =
        state.role === "estudiante"
          ? "No hay reservas que mostrar para este rol."
          : "Todavía no tienes reservas. Usa el formulario o haz clic en una franja libre.";
      dom.reservationList.appendChild(empty);
      return;
    }

    items.forEach((reservation) => {
      const card = document.createElement("article");
      card.className = `reservation ${reservation.status}`;

      const purpose = reservation.purpose || "Reserva de laboratorio";
      const requesterNote =
        state.role === "admin"
          ? ` · ${escapeHtml(reservation.requester.full_name)}`
          : "";

      card.innerHTML = `
        <div class="res-top">
          <span class="room-pill">${reservation.room.code}</span>
          <span class="badge ${reservation.status}">
            ${reservation.status === "active" ? "Activa" : "Cancelada"}
          </span>
        </div>
        <p class="res-purpose">${escapeHtml(purpose)}</p>
        <p class="res-meta">${fmtReservationDate(reservation.start)} · ${reservation.start.slice(11, 16)}–${reservation.end.slice(11, 16)}</p>
        <p class="res-meta">${reservation.attendees} asistentes${requesterNote}</p>
      `;

      const actions = document.createElement("div");
      actions.className = "res-actions";

      if (canManage(reservation)) {
        const move = document.createElement("button");
        move.type = "button";
        move.className = "btn tiny";
        move.textContent = "Mover";
        move.addEventListener("click", () => startMove(reservation));

        const cancel = document.createElement("button");
        cancel.type = "button";
        cancel.className = "btn tiny danger";
        cancel.textContent = "Cancelar";
        cancel.addEventListener("click", () => cancelReservation(reservation));

        actions.append(move, cancel);
      } else if (reservation.status === "active") {
        const note = document.createElement("span");
        note.className = "res-note";
        if (
          state.role === "docente" &&
          reservation.requester.email !== currentUser().email
        ) {
          note.textContent = "Reserva de otro docente";
        } else if (new Date(reservation.start).getTime() < Date.now()) {
          note.textContent = "Reserva pasada";
        } else {
          note.textContent = "Fuera del plazo de 2 h";
        }
        actions.appendChild(note);
      }

      if (actions.childNodes.length) card.appendChild(actions);
      dom.reservationList.appendChild(card);
    });
  }

  /* ---------------------------------------------------------- *
   * Formulario
   * ---------------------------------------------------------- */

  function syncFormRoom() {
    const room = currentRoom();
    dom.roomSelect.value = String(room.id);

    if (dom.roomSelect.dataset.roomId !== String(room.id)) {
      dom.roomSelect.dataset.roomId = String(room.id);
      rebuildTimeOptions();
    }

    dom.roomHelp.textContent = `${room.capacity} puestos · mínimo ${room.min_students} · ${room.opens_at}–${room.closes_at} · máx ${room.max_hours} h`;
    dom.attendeesHelp.textContent = `Entre ${room.min_students} y ${room.capacity} asistentes.`;
    dom.attendeesInput.min = String(room.min_students);
    dom.attendeesInput.max = String(room.capacity);
  }

  function hasOption(select, value) {
    return Array.from(select.options).some((option) => option.value === value);
  }

  function addTimeOption(select, minutes) {
    const option = document.createElement("option");
    option.value = timeFromMinutes(minutes);
    option.textContent = timeFromMinutes(minutes);
    select.appendChild(option);
  }

  function rebuildTimeOptions() {
    const room = currentRoom();
    const open = parseTime(room.opens_at);
    const close = parseTime(room.closes_at);
    const step = room.slot_minutes;
    const previousStart = dom.startSelect.value;
    const previousEnd = dom.endSelect.value;

    dom.startSelect.innerHTML = "";
    for (let minutes = open; minutes + step <= close; minutes += step) {
      addTimeOption(dom.startSelect, minutes);
    }

    dom.endSelect.innerHTML = "";
    for (let minutes = open + step; minutes <= close; minutes += step) {
      addTimeOption(dom.endSelect, minutes);
    }

    if (hasOption(dom.startSelect, previousStart)) {
      dom.startSelect.value = previousStart;
    }
    if (hasOption(dom.endSelect, previousEnd)) {
      dom.endSelect.value = previousEnd;
    }

    ensureTimeOrder();
  }

  function ensureTimeOrder() {
    const start = dom.startSelect.value;
    const end = dom.endSelect.value;
    if (!start || !end) return;
    if (parseTime(end) <= parseTime(start)) {
      const room = currentRoom();
      const next = parseTime(start) + room.slot_minutes;
      if (next <= parseTime(room.closes_at)) {
        dom.endSelect.value = timeFromMinutes(next);
      }
    }
  }

  function selectTime(start, end) {
    if (hasOption(dom.startSelect, start)) dom.startSelect.value = start;
    if (hasOption(dom.endSelect, end)) dom.endSelect.value = end;
    ensureTimeOrder();
  }

  function setFormDefaults() {
    const room = currentRoom();
    dom.dateInput.value = dateIso(addDays(data.today, 1));
    dom.dateInput.min = dateIso(data.today);
    rebuildTimeOptions();
    selectTime("08:00", "10:00");
    dom.attendeesInput.value = String(room.min_students);
    dom.purposeInput.value = "";
    clearFeedback();
  }

  function fillFromSlot(date, start, end) {
    if (state.role === "estudiante") {
      showToast(
        "Los estudiantes solo consultan la disponibilidad. Cambia el rol para reservar.",
        "warn",
      );
      return;
    }
    dom.dateInput.value = date;
    selectTime(start, end);
    flashForm();
    dom.formFeedback.scrollIntoView({ behavior: "smooth", block: "nearest" });
    dom.startSelect.focus({ preventScroll: true });
  }

  function flashForm() {
    const panel = dom.form.closest(".form-panel");
    if (!panel) return;
    panel.classList.remove("flash");
    window.requestAnimationFrame(() => panel.classList.add("flash"));
    window.setTimeout(() => panel.classList.remove("flash"), 900);
  }

  function updateFormModeUI() {
    const student = state.role === "estudiante";
    const moving = state.mode === "move";

    dom.formTitle.textContent = moving ? "Mover reserva" : "Nueva reserva";
    dom.formSubtitle.textContent = moving
      ? "Cambia la fecha y la franja; la reserva conserva su ID."
      : "Completa los datos de la franja.";
    dom.submitBtn.textContent = moving ? "Guardar nuevo horario" : "Reservar";
    dom.exitMove.hidden = !moving;

    dom.roomSelect.disabled = student || moving;
    dom.dateInput.disabled = student;
    dom.startSelect.disabled = student;
    dom.endSelect.disabled = student;
    dom.attendeesInput.disabled = student || moving;
    dom.purposeInput.disabled = student || moving;
    dom.submitBtn.disabled = student;
  }

  function readForm() {
    return {
      room: currentRoom(),
      date: dom.dateInput.value,
      startTime: dom.startSelect.value,
      endTime: dom.endSelect.value,
      attendees: Number(dom.attendeesInput.value),
      purpose: dom.purposeInput.value.trim(),
    };
  }

  function validate({ room, date, startTime, endTime, attendees, ignoreId }) {
    if (!date || !startTime || !endTime) {
      return error(400, "validation_error", "Completa la fecha, el inicio y el fin.");
    }

    if (!Number.isInteger(attendees) || attendees <= 0) {
      return error(400, "validation_error", "Los asistentes deben ser un entero positivo.");
    }

    const start = `${date}T${startTime}:00${OFFSET}`;
    const end = `${date}T${endTime}:00${OFFSET}`;
    const startMs = new Date(start).getTime();
    const endMs = new Date(end).getTime();

    if (!Number.isFinite(startMs) || !Number.isFinite(endMs)) {
      return error(400, "invalid_date", "La fecha no tiene un formato válido.");
    }

    const open = parseTime(room.opens_at);
    const close = parseTime(room.closes_at);
    const startMinutes = minutesOfDay(start);
    const endMinutes = minutesOfDay(end);

    if (!(startMs < endMs)) {
      return error(422, "invalid_time_range", "La hora de fin debe ser posterior a la de inicio.");
    }

    if (startMs <= Date.now()) {
      return error(422, "reservation_in_past", "La reserva debe ser para una fecha y hora futuras.");
    }

    if (startMinutes < open || endMinutes > close) {
      return error(
        422,
        "outside_opening_hours",
        `La sala atiende de ${room.opens_at} a ${room.closes_at}.`,
        { opens_at: room.opens_at, closes_at: room.closes_at },
      );
    }

    if (
      (startMinutes - open) % room.slot_minutes !== 0 ||
      (endMinutes - open) % room.slot_minutes !== 0
    ) {
      return error(
        422,
        "slot_misaligned",
        `Las franjas de ${room.code} empiezan cada ${room.slot_minutes} minutos desde las ${room.opens_at}.`,
      );
    }

    if (endMinutes - startMinutes > room.max_hours * 60) {
      return error(
        422,
        "duration_exceeds_max",
        `La duración máxima es de ${room.max_hours} horas.`,
      );
    }

    if (attendees < room.min_students) {
      return error(
        422,
        "attendees_below_minimum",
        `La sala exige un mínimo de ${room.min_students} estudiantes.`,
        {
          room_id: room.id,
          min_students: room.min_students,
          attendees,
        },
      );
    }

    if (attendees > room.capacity) {
      return error(
        422,
        "attendees_above_capacity",
        `La sala admite máximo ${room.capacity} asistentes.`,
        {
          room_id: room.id,
          capacity: room.capacity,
          attendees,
        },
      );
    }

    const clash = data.reservations.find(
      (reservation) =>
        reservation.id !== ignoreId &&
        reservation.status === "active" &&
        reservation.room.id === room.id &&
        overlaps(
          startMs,
          endMs,
          new Date(reservation.start).getTime(),
          new Date(reservation.end).getTime(),
        ),
    );

    if (clash) {
      return error(
        409,
        "reservation_overlap",
        `La franja ${startTime}–${endTime} se cruza con otra reserva activa de ${room.code}.`,
        { room_id: room.id, conflicting_reservation_id: clash.id },
      );
    }

    return { ok: true, start, end };
  }

  function error(status, code, message, details) {
    return { ok: false, status, code, message, details };
  }

  function showFeedback(result) {
    if (result.ok) return;
    dom.formFeedback.innerHTML = `
      <div class="alert error">
        <div class="alert-head">
          <span class="status-code">${result.status}</span>
          <strong>${escapeHtml(result.code)}</strong>
        </div>
        <p>${escapeHtml(result.message)}</p>
        ${
          result.details
            ? `<pre>${escapeHtml(JSON.stringify(result.details, null, 2))}</pre>`
            : ""
        }
      </div>`;
  }

  function showSuccess(status, title, detail) {
    dom.formFeedback.innerHTML = `
      <div class="alert success">
        <div class="alert-head">
          <span class="status-code">${status}</span>
          <strong>${escapeHtml(title)}</strong>
        </div>
        <p>${escapeHtml(detail)}</p>
      </div>`;
  }

  function clearFeedback() {
    dom.formFeedback.innerHTML = "";
  }

  function startMove(reservation) {
    state.mode = "move";
    state.movingId = reservation.id;
    state.roomId = reservation.room.id;

    render();

    dom.dateInput.value = reservation.start.slice(0, 10);
    rebuildTimeOptions();
    dom.startSelect.value = reservation.start.slice(11, 16);
    dom.endSelect.value = reservation.end.slice(11, 16);
    dom.attendeesInput.value = String(reservation.attendees);
    dom.purposeInput.value = reservation.purpose || "";

    updateFormModeUI();
    clearFeedback();
    flashForm();
    dom.form.scrollIntoView({ behavior: "smooth", block: "start" });
    dom.startSelect.focus({ preventScroll: true });
  }

  function exitMoveMode() {
    state.mode = "create";
    state.movingId = null;
    setFormDefaults();
    updateFormModeUI();
  }

  function createReservation(validation) {
    const form = readForm();
    const room = form.room;
    const user = currentUser();

    data.reservations.push({
      id: Math.max(...data.reservations.map((item) => item.id)) + 1,
      room: {
        id: room.id,
        code: room.code,
        name: room.name,
        building: room.building,
        capacity: room.capacity,
      },
      requester: {
        id: user.id,
        full_name: user.full_name,
        email: user.email,
      },
      start: validation.start,
      end: validation.end,
      attendees: form.attendees,
      purpose: form.purpose || "Reserva de laboratorio",
      status: "active",
      created_at: nowIso(),
      updated_at: nowIso(),
      cancelled_at: null,
      cancel_reason: null,
      can_cancel: true,
      can_move: true,
    });

    render();
    setFormDefaults();
    showSuccess(201, "Reserva creada", `La API respondería 201 con la reserva de ${room.code}.`);
    showToast("Reserva creada. La franja quedó ocupada.", "ok");
  }

  function moveReservation(validation) {
    const target = data.reservations.find((item) => item.id === state.movingId);
    if (!target) return;

    target.start = validation.start;
    target.end = validation.end;
    target.updated_at = nowIso();
    target.can_cancel = true;
    target.can_move = true;

    const roomCode = target.room.code;
    state.mode = "create";
    state.movingId = null;

    render();
    setFormDefaults();
    showSuccess(200, "Reserva movida", `La reserva de ${roomCode} conservó su ID.`);
    showToast("Reserva movida. Se liberó la franja anterior.", "ok");
  }

  function cancelReservation(reservation) {
    const when = `${fmtReservationDate(reservation.start)} de ${reservation.start.slice(11, 16)} a ${reservation.end.slice(11, 16)}`;
    const confirmed = window.confirm(
      `¿Cancelar la reserva de ${reservation.room.code} el ${when}?`,
    );
    if (!confirmed) return;

    reservation.status = "cancelled";
    reservation.cancelled_at = nowIso();
    reservation.updated_at = nowIso();
    reservation.cancel_reason = "Cambio de clase";
    reservation.can_cancel = false;
    reservation.can_move = false;

    render();
    setFormDefaults();
    showToast("Reserva cancelada (200). La franja volvió a quedar libre.", "ok");
  }

  /* ---------------------------------------------------------- *
   * Utilidades de UI
   * ---------------------------------------------------------- */

  function escapeHtml(value) {
    const replacements = {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    };
    return String(value).replace(/[&<>"']/g, (char) => replacements[char]);
  }

  let toastTimer = null;

  function showToast(message, type) {
    window.clearTimeout(toastTimer);
    dom.toast.textContent = message;
    dom.toast.className = `toast ${type || "info"}`;
    dom.toast.hidden = false;

    toastTimer = window.setTimeout(() => {
      dom.toast.hidden = true;
    }, 4200);
  }

  /* ---------------------------------------------------------- *
   * Eventos
   * ---------------------------------------------------------- */

  function initFilters() {
    const buildings = Array.from(
      new Set(data.rooms.map((room) => room.building)),
    );
    buildings.forEach((building) => {
      const option = document.createElement("option");
      option.value = building;
      option.textContent = building;
      dom.filterBuilding.appendChild(option);
    });
  }

  function applyFilters() {
    state.filters.building = dom.filterBuilding.value;
    state.filters.minCapacity = Number(dom.filterCapacity.value) || 0;

    const rooms = visibleRooms();
    if (!rooms.some((room) => room.id === state.roomId)) {
      if (state.mode === "move") {
        exitMoveMode();
      }
      if (rooms.length) {
        state.roomId = rooms[0].id;
      }
    }

    render();
  }

  function populateRoomSelect() {
    data.rooms.forEach((room) => {
      const option = document.createElement("option");
      option.value = String(room.id);
      option.textContent = `${room.code} · ${room.name}`;
      dom.roomSelect.appendChild(option);
    });
  }

  function bindEvents() {
    dom.roleSelect.addEventListener("change", () => {
      state.role = dom.roleSelect.value;
      if (state.role === "estudiante" && state.mode === "move") {
        exitMoveMode();
      }
      render();
    });

    dom.prevWeek.addEventListener("click", () => {
      state.weekStart = addDays(state.weekStart, -7);
      render();
    });

    dom.nextWeek.addEventListener("click", () => {
      state.weekStart = addDays(state.weekStart, 7);
      render();
    });

    dom.thisWeek.addEventListener("click", () => {
      state.weekStart = mondayOf(bogotaParts());
      render();
    });

    dom.filterBuilding.addEventListener("change", applyFilters);
    dom.filterCapacity.addEventListener("input", applyFilters);

    dom.roomSelect.addEventListener("change", () => {
      state.roomId = Number(dom.roomSelect.value);
      render();
    });

    dom.startSelect.addEventListener("change", ensureTimeOrder);

    dom.form.addEventListener("submit", (event) => {
      event.preventDefault();
      if (state.role === "estudiante") return;

      const form = readForm();
      const ignoreId = state.mode === "move" ? state.movingId : null;
      const result = validate({ ...form, ignoreId });

      if (!result.ok) {
        showFeedback(result);
        return;
      }

      if (state.mode === "move") {
        moveReservation(result);
      } else {
        createReservation(result);
      }
    });

    dom.exitMove.addEventListener("click", () => {
      exitMoveMode();
      render();
    });
  }

  function init() {
    state.weekStart = mondayOf(data.today);
    populateRoomSelect();
    initFilters();
    bindEvents();
    render();
    setFormDefaults();
  }

  init();
})();
