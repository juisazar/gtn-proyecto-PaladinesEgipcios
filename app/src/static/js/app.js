/* ============================================================
 * Interfaz conectada a la API real — entregable #15
 *
 * No hay datos falsos: las salas, la disponibilidad y las reservas
 * se cargan desde /api. La sesión se mantiene con cookie y todas las
 * escrituras envían el header X-CSRFToken.
 * ============================================================ */
(function () {
  "use strict";

  const API_BASE = document.body.dataset.apiBase || "/api";
  const OFFSET = "-05:00";
  const SESSION_HINT = "gtn-ui-session";
  const DAY_NAMES = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];
  const MONTHS = [
    "ene", "feb", "mar", "abr", "may", "jun",
    "jul", "ago", "sep", "oct", "nov", "dic",
  ];

  const state = {
    user: null,
    csrf: null,
    rooms: [],
    availability: { from: null, to: null, items: [] },
    reservations: [],
    weekStart: null,
    roomId: null,
    mode: "create",
    movingId: null,
    filters: { building: "", minCapacity: 0 },
    loading: 0,
  };

  const el = (id) => document.getElementById(id);

  const dom = {
    loginView: el("login-view"),
    loginForm: el("login-form"),
    loginEmail: el("login-email"),
    loginPassword: el("login-password"),
    loginSubmit: el("login-submit"),
    loginFeedback: el("login-feedback"),

    appView: el("app-view"),
    sessionActions: el("session-actions"),
    userAvatar: el("user-avatar"),
    userName: el("user-name"),
    userRole: el("user-role"),
    logoutBtn: el("logout-btn"),

    loadingBar: el("loading-bar"),
    toast: el("toast"),

    weekLabel: el("week-label"),
    prevWeek: el("prev-week"),
    nextWeek: el("next-week"),
    thisWeek: el("this-week"),
    refreshBtn: el("refresh-btn"),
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
  };

  const pad = (value) => String(value).padStart(2, "0");

  /* ---------------------------------------------------------- *
   * Fechas (Bogotá)
   * ---------------------------------------------------------- */

  function todayParts() {
    const formatted = new Intl.DateTimeFormat("en-CA", {
      timeZone: "America/Bogota",
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).format(new Date());
    const [year, month, day] = formatted.split("-").map(Number);
    return { year, month, day };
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

  function isToday(parts) {
    const today = todayParts();
    return (
      parts.year === today.year &&
      parts.month === today.month &&
      parts.day === today.day
    );
  }

  function fmtWeekRange(start) {
    const end = addDays(start, 6);
    if (start.month === end.month) {
      return `Semana del ${start.day} al ${end.day} de ${MONTHS[start.month - 1]} de ${start.year}`;
    }
    return `Semana del ${start.day} ${MONTHS[start.month - 1]} al ${end.day} ${MONTHS[end.month - 1]} de ${end.year}`;
  }

  function fmtReservationDate(iso) {
    const parts = partsFromIso(iso);
    const weekday = dateAt(parts).getDay();
    const names = ["Dom", "Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"];
    return `${names[weekday]} ${pad(parts.day)} ${MONTHS[parts.month - 1]}`;
  }

  function timeOf(iso) {
    return iso.slice(11, 16);
  }

  function parseTime(value) {
    return Number(value.slice(0, 2)) * 60 + Number(value.slice(3, 5));
  }

  function timeFromMinutes(totalMinutes) {
    return `${pad(Math.floor(totalMinutes / 60))}:${pad(totalMinutes % 60)}`;
  }

  function buildIso(date, time) {
    return `${date}T${time}:00${OFFSET}`;
  }

  function initials(name) {
    return name
      .split(/\s+/)
      .filter(Boolean)
      .slice(0, 2)
      .map((part) => part[0].toUpperCase())
      .join("");
  }

  function roleLabel(role) {
    return { docente: "Docente", admin: "Administrador", estudiante: "Estudiante" }[role] || role;
  }

  function hasSessionHint() {
    try {
      return localStorage.getItem(SESSION_HINT) === "1";
    } catch (error) {
      return false;
    }
  }

  function setSessionHint() {
    try {
      localStorage.setItem(SESSION_HINT, "1");
    } catch (error) {
      // Sin localStorage la sesión se restaura solo dentro de esta pestaña.
    }
  }

  function clearSessionHint() {
    try {
      localStorage.removeItem(SESSION_HINT);
    } catch (error) {
      // Nada que limpiar.
    }
  }

  /* ---------------------------------------------------------- *
   * Cliente HTTP
   * ---------------------------------------------------------- */

  class ApiError extends Error {
    constructor(status, payload) {
      super(payload?.error?.message || `Error HTTP ${status}`);
      this.name = "ApiError";
      this.status = status;
      this.payload = payload;
      this.code = payload?.error?.code;
    }
  }

  async function apiFetch(path, { method = "GET", body = null, csrf = false, retry = true } = {}) {
    const headers = { Accept: "application/json" };
    if (body !== null) headers["Content-Type"] = "application/json";
    if (csrf) headers["X-CSRFToken"] = state.csrf || "";

    const response = await fetch(`${API_BASE}${path}`, {
      method,
      headers,
      credentials: "same-origin",
      body: body !== null ? JSON.stringify(body) : undefined,
    });

    if (response.status === 204) return null;

    const contentType = response.headers.get("content-type") || "";
    const payload = contentType.includes("application/json")
      ? await response.json()
      : null;

    if (!response.ok) {
      if (
        response.status === 403 &&
        payload?.error?.code === "csrf_failed" &&
        retry
      ) {
        await refreshCsrf();
        return apiFetch(path, { method, body, csrf, retry: false });
      }
      throw new ApiError(response.status, payload);
    }

    return payload;
  }

  async function refreshCsrf() {
    const data = await apiFetch("/auth/csrf", { retry: false });
    state.csrf = data.csrf_token;
    return state.csrf;
  }

  function normalizeError(err) {
    if (err instanceof ApiError) {
      return {
        status: err.status,
        code: err.code || "error",
        message: err.message,
        details: err.payload?.error?.details,
      };
    }
    if (err instanceof TypeError) {
      return {
        status: 0,
        code: "network_error",
        message: "No se pudo conectar con la API. Revisa tu conexión.",
      };
    }
    return {
      status: 0,
      code: "unexpected_error",
      message: err?.message || "Ocurrió un error inesperado.",
    };
  }

  /* ---------------------------------------------------------- *
   * Carga de datos
   * ---------------------------------------------------------- */

  function availabilityQuery() {
    const params = new URLSearchParams({
      from: dateIso(state.weekStart),
      to: dateIso(addDays(state.weekStart, 6)),
    });
    if (state.filters.building) params.set("building", state.filters.building);
    if (state.filters.minCapacity > 0) {
      params.set("min_capacity", String(state.filters.minCapacity));
    }
    return params.toString();
  }

  async function fetchReservations() {
    if (!state.user || state.user.role === "estudiante") return [];
    const scope = state.user.role === "admin" ? "all" : "own";
    const data = await apiFetch(
      `/reservations?status=all&scope=${scope}&limit=100`,
    );
    return data.items || [];
  }

  async function loadInitialData() {
    await withLoading(async () => {
      const [roomsData, availabilityData, reservations] = await Promise.all([
        apiFetch("/rooms"),
        apiFetch(`/availability?${availabilityQuery()}`),
        fetchReservations(),
      ]);
      state.rooms = roomsData.items || [];
      state.availability = availabilityData;
      state.reservations = reservations;
      ensureRoomSelection();
    });
  }

  async function refreshData() {
    await withLoading(async () => {
      const [availabilityData, reservations] = await Promise.all([
        apiFetch(`/availability?${availabilityQuery()}`),
        fetchReservations(),
      ]);
      state.availability = availabilityData;
      state.reservations = reservations;
      ensureRoomSelection();
    });
    render();
  }

  async function loadAvailabilityOnly() {
    await withLoading(async () => {
      state.availability = await apiFetch(
        `/availability?${availabilityQuery()}`,
      );
      ensureRoomSelection();
    });
    render();
  }

  /* ---------------------------------------------------------- *
   * Estado derivado
   * ---------------------------------------------------------- */

  function filteredRooms() {
    return state.rooms.filter((room) => {
      const matchesBuilding =
        !state.filters.building || room.building === state.filters.building;
      const matchesCapacity = room.capacity >= state.filters.minCapacity;
      return room.active !== false && matchesBuilding && matchesCapacity;
    });
  }

  function currentRoom() {
    const rooms = filteredRooms();
    if (!rooms.length) return null;
    return (
      state.rooms.find((room) => room.id === state.roomId) ||
      rooms[0] ||
      null
    );
  }

  function ensureRoomSelection() {
    const rooms = filteredRooms();
    if (!rooms.some((room) => room.id === state.roomId)) {
      state.roomId = rooms[0]?.id ?? null;
    }
  }

  function isStudent() {
    return state.user?.role === "estudiante";
  }

  /* ---------------------------------------------------------- *
   * Sesión y autenticación
   * ---------------------------------------------------------- */

  async function boot() {
    dom.appView.hidden = true;
    dom.loginView.hidden = false;
    dom.sessionActions.hidden = true;
    dom.loginFeedback.innerHTML = "";
    document.querySelector(".skip-link").setAttribute("href", "#login-view");
    dom.loginSubmit.disabled = true;
    dom.loginSubmit.textContent = "Conectando…";

    try {
      await refreshCsrf();
      if (!hasSessionHint()) {
        showLogin("");
        return;
      }
      const me = await apiFetch("/auth/me", { retry: false });
      await enterSession(me.user, me.csrf_token);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        showLogin("");
      } else {
        showLogin(normalizeError(err).message, "error");
      }
    } finally {
      dom.loginSubmit.disabled = false;
      dom.loginSubmit.textContent = "Entrar";
    }
  }

  async function enterSession(user, csrf) {
    state.user = user;
    state.csrf = csrf;
    state.weekStart = mondayOf(todayParts());
    state.roomId = null;
    state.mode = "create";
    state.movingId = null;
    state.filters = { building: "", minCapacity: 0 };
    state.rooms = [];
    state.availability = { from: null, to: null, items: [] };
    state.reservations = [];
    setSessionHint();

    dom.filterBuilding.value = "";
    dom.filterCapacity.value = "";
    dom.loginView.hidden = true;
    dom.appView.hidden = false;
    dom.sessionActions.hidden = false;
    document.querySelector(".skip-link").setAttribute("href", "#main");
    dom.loginFeedback.innerHTML = "";
    dom.loginPassword.value = "";

    renderUser();
    await loadInitialData();
    populateRoomSelect();
    populateBuildingFilter();
    render();
    setFormDefaults();
  }

  async function handleLogin(event) {
    event.preventDefault();

    const email = dom.loginEmail.value.trim();
    const password = dom.loginPassword.value;
    if (!email || !password) {
      showLoginError({
        status: 400,
        code: "validation_error",
        message: "Ingresa tu correo y contraseña.",
      });
      return;
    }

    dom.loginFeedback.innerHTML = "";
    dom.loginSubmit.disabled = true;
    dom.loginSubmit.textContent = "Entrando…";
    setLoading(1);

    try {
      await refreshCsrf();
      const data = await apiFetch("/auth/login", {
        method: "POST",
        body: { email, password },
        csrf: true,
        retry: false,
      });
      await enterSession(data.user, data.csrf_token);
      showToast(`Bienvenido, ${data.user.full_name}.`, "ok");
    } catch (err) {
      showLoginError(normalizeError(err));
    } finally {
      setLoading(-1);
      dom.loginSubmit.disabled = false;
      dom.loginSubmit.textContent = "Entrar";
    }
  }

  async function handleLogout() {
    setLoading(1);
    try {
      await apiFetch("/auth/logout", { method: "POST", csrf: true });
    } catch (err) {
      // La sesión se cierra igualmente en el cliente.
    } finally {
      setLoading(-1);
      showLogin("Sesión cerrada.");
    }
  }

  function showLogin(message, type = "info") {
    clearSessionHint();
    state.user = null;
    state.csrf = null;
    state.rooms = [];
    state.availability = { from: null, to: null, items: [] };
    state.reservations = [];
    state.mode = "create";
    state.movingId = null;
    state.roomId = null;

    dom.appView.hidden = true;
    dom.loginView.hidden = false;
    dom.sessionActions.hidden = true;
    document.querySelector(".skip-link").setAttribute("href", "#login-view");
    dom.loginPassword.value = "";
    dom.loginFeedback.innerHTML = message
      ? `<div class="alert ${type}"><p>${escapeHtml(message)}</p></div>`
      : "";
    dom.loginSubmit.disabled = false;
    dom.loginSubmit.textContent = "Entrar";
    window.setTimeout(() => dom.loginEmail.focus(), 0);
  }

  function showLoginError(result) {
    clearSessionHint();
    dom.loginView.hidden = false;
    dom.appView.hidden = true;
    dom.sessionActions.hidden = true;
    dom.loginFeedback.innerHTML = `
      <div class="alert error">
        <div class="alert-head">
          <span class="status-code">${result.status || "red"}</span>
          <strong>${escapeHtml(result.code)}</strong>
        </div>
        <p>${escapeHtml(result.message)}</p>
      </div>`;
  }

  /* ---------------------------------------------------------- *
   * Render
   * ---------------------------------------------------------- */

  function render() {
    if (!state.user) return;
    renderUser();
    renderWeekLabel();
    renderRoomTabs();
    renderGrid();
    renderList();
    syncFormRoom();
    updateFormModeUI();
  }

  function renderUser() {
    if (!state.user) {
      dom.sessionActions.hidden = true;
      return;
    }
    dom.userName.textContent = state.user.full_name;
    dom.userAvatar.textContent = initials(state.user.full_name);
    dom.userRole.textContent = roleLabel(state.user.role);
    dom.sessionActions.hidden = false;
    dom.roleNotice.hidden = !isStudent();
  }

  function renderWeekLabel() {
    dom.weekLabel.textContent = fmtWeekRange(state.weekStart);
  }

  function renderRoomTabs() {
    const rooms = filteredRooms();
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
      button.innerHTML = `<strong>${escapeHtml(room.code)}</strong><span>${room.capacity} puestos</span>`;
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

    if (!room) {
      dom.roomChip.textContent = "Sin salas";
      dom.roomHint.textContent = "";
      dom.freeCount.textContent = "";
      const tbody = document.createElement("tbody");
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.className = "grid-empty";
      cell.colSpan = 8;
      cell.textContent = state.rooms.length
        ? "No hay salas que cumplan los filtros."
        : "No hay salas activas para mostrar.";
      row.appendChild(cell);
      tbody.appendChild(row);
      table.appendChild(tbody);
      return;
    }

    dom.roomChip.textContent = `${room.code} · ${room.name}`;
    dom.roomHint.textContent = `${room.building} · ${room.capacity} puestos · mínimo ${room.min_students} · ${room.opens_at}–${room.closes_at}`;

    const item = state.availability.items?.find(
      (candidate) => candidate.room.id === room.id,
    );
    const days = item?.days || [];

    if (!days.length) {
      dom.freeCount.textContent = "";
      const tbody = document.createElement("tbody");
      const row = document.createElement("tr");
      const cell = document.createElement("td");
      cell.className = "grid-empty";
      cell.colSpan = 8;
      cell.textContent = "No hay disponibilidad para esta semana.";
      row.appendChild(cell);
      tbody.appendChild(row);
      table.appendChild(tbody);
      return;
    }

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

    days.forEach((day) => {
      const parts = partsFromIso(day.date);
      const index = (dateAt(parts).getDay() + 6) % 7;
      const th = document.createElement("th");
      th.scope = "col";
      th.className = "day-col" + (isToday(parts) ? " is-today" : "");
      th.innerHTML = `<span class="day-name">${DAY_NAMES[index]}</span><span class="day-number">${pad(parts.day)}</span>`;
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
      timeCell.textContent = `${timeOf(days[0].slots[slotIndex].start)} – ${timeOf(days[0].slots[slotIndex].end)}`;
      row.appendChild(timeCell);

      days.forEach((day) => {
        const slot = day.slots[slotIndex];
        if (!slot) return;
        const cell = document.createElement("td");
        const button = document.createElement("button");
        const isFree = slot.status === "free";
        const label = `${fmtReservationDate(slot.start)}: ${timeOf(slot.start)} a ${timeOf(slot.end)}`;

        button.type = "button";
        button.className = `slot slot-${slot.status}`;
        button.setAttribute(
          "aria-label",
          `${label}, ${isFree ? "libre" : "ocupada"}`,
        );
        button.title = isFree
          ? `${label} · Libre`
          : `${label} · Ocupada (la API responde 409)`;
        button.innerHTML =
          '<span class="slot-dot" aria-hidden="true"></span>' +
          `<span class="slot-text">${isFree ? "Libre" : "Ocupada"}</span>`;

        button.addEventListener("click", () => {
          if (isFree) {
            fillFromSlot(day.date, timeOf(slot.start), timeOf(slot.end));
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
    if (!state.user) return;

    const items = isStudent() ? [] : [...state.reservations];
    items.sort((a, b) => {
      if (a.status !== b.status) return a.status === "active" ? -1 : 1;
      return new Date(a.start).getTime() - new Date(b.start).getTime();
    });

    const active = items.filter((item) => item.status === "active").length;
    dom.resCount.textContent = String(active);
    dom.listTitleText.textContent =
      state.user.role === "admin" ? "Reservas del sistema" : "Mis reservas";

    if (isStudent()) {
      dom.listSubtitle.textContent =
        "Tu rol de estudiante solo permite consultar la disponibilidad.";
    } else if (state.user.role === "admin") {
      dom.listSubtitle.textContent =
        "Como administrador ves las reservas de todos los docentes.";
    } else {
      dom.listSubtitle.textContent = "Tus reservas activas y canceladas.";
    }

    dom.reservationList.innerHTML = "";

    if (!items.length) {
      const empty = document.createElement("p");
      empty.className = "empty-state";
      empty.textContent = isStudent()
        ? "No hay reservas que mostrar para este rol."
        : "Todavía no hay reservas. Usa el formulario o haz clic en una franja libre.";
      dom.reservationList.appendChild(empty);
      return;
    }

    items.forEach((reservation) => {
      const card = document.createElement("article");
      card.className = `reservation ${reservation.status}`;

      const purpose = reservation.purpose || "Reserva de laboratorio";
      const requesterNote =
        state.user.role === "admin"
          ? ` · ${escapeHtml(reservation.requester.full_name)}`
          : "";

      card.innerHTML = `
        <div class="res-top">
          <span class="room-pill">${escapeHtml(reservation.room.code)}</span>
          <span class="badge ${reservation.status}">
            ${reservation.status === "active" ? "Activa" : "Cancelada"}
          </span>
        </div>
        <p class="res-purpose">${escapeHtml(purpose)}</p>
        <p class="res-meta">${fmtReservationDate(reservation.start)} · ${timeOf(reservation.start)}–${timeOf(reservation.end)}</p>
        <p class="res-meta">${reservation.attendees} asistentes${requesterNote}</p>
      `;

      const actions = document.createElement("div");
      actions.className = "res-actions";

      if (reservation.status === "active") {
        if (reservation.can_move) {
          const move = document.createElement("button");
          move.type = "button";
          move.className = "btn tiny";
          move.dataset.action = "move";
          move.dataset.id = String(reservation.id);
          move.textContent = "Mover";
          actions.appendChild(move);
        }
        if (reservation.can_cancel) {
          const cancel = document.createElement("button");
          cancel.type = "button";
          cancel.className = "btn tiny danger";
          cancel.dataset.action = "cancel";
          cancel.dataset.id = String(reservation.id);
          cancel.textContent = "Cancelar";
          actions.appendChild(cancel);
        }
        if (!reservation.can_move && !reservation.can_cancel) {
          const note = document.createElement("span");
          note.className = "res-note";
          note.textContent =
            new Date(reservation.start).getTime() < Date.now()
              ? "Reserva pasada"
              : "Fuera del plazo de 2 h";
          actions.appendChild(note);
        }
      }

      if (actions.childNodes.length) card.appendChild(actions);
      dom.reservationList.appendChild(card);
    });
  }

  /* ---------------------------------------------------------- *
   * Formulario
   * ---------------------------------------------------------- */

  function populateRoomSelect() {
    dom.roomSelect.innerHTML = "";
    state.rooms.forEach((room) => {
      const option = document.createElement("option");
      option.value = String(room.id);
      option.textContent = `${room.code} · ${room.name}`;
      dom.roomSelect.appendChild(option);
    });
  }

  function populateBuildingFilter() {
    const current = dom.filterBuilding.value;
    dom.filterBuilding.innerHTML = "";

    const all = document.createElement("option");
    all.value = "";
    all.textContent = "Todos";
    dom.filterBuilding.appendChild(all);

    const buildings = Array.from(
      new Set(state.rooms.map((room) => room.building)),
    ).sort();
    buildings.forEach((building) => {
      const option = document.createElement("option");
      option.value = building;
      option.textContent = building;
      dom.filterBuilding.appendChild(option);
    });

    if (buildings.includes(current)) dom.filterBuilding.value = current;
  }

  function syncFormRoom() {
    const room = currentRoom();
    if (!room) {
      dom.roomHelp.textContent = "No hay salas disponibles.";
      dom.attendeesHelp.textContent = "";
      dom.dateInput.disabled = true;
      dom.startSelect.disabled = true;
      dom.endSelect.disabled = true;
      dom.submitBtn.disabled = true;
      return;
    }

    if (dom.roomSelect.options.length !== state.rooms.length) {
      populateRoomSelect();
    }
    dom.roomSelect.value = String(room.id);
    if (dom.roomSelect.dataset.roomId !== String(room.id)) {
      dom.roomSelect.dataset.roomId = String(room.id);
      rebuildTimeOptions();
    }

    dom.roomHelp.textContent = `${room.capacity} puestos · mínimo ${room.min_students} · ${room.opens_at}–${room.closes_at} · máx ${room.max_hours} h`;
    dom.attendeesHelp.textContent = `Entre ${room.min_students} y ${room.capacity} asistentes.`;
    dom.attendeesInput.min = String(room.min_students);
    dom.attendeesInput.max = String(room.capacity);
    dom.dateInput.min = dateIso(todayParts());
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
    if (!room) return;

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
    if (!dom.startSelect.value && dom.startSelect.options.length) {
      dom.startSelect.selectedIndex = 0;
    }
    if (!dom.endSelect.value && dom.endSelect.options.length) {
      dom.endSelect.selectedIndex = 0;
    }
    ensureTimeOrder();
  }

  function ensureTimeOrder() {
    const start = dom.startSelect.value;
    const end = dom.endSelect.value;
    if (!start || !end) return;
    if (parseTime(end) <= parseTime(start)) {
      const room = currentRoom();
      if (!room) return;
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
    if (!room) return;

    dom.dateInput.value = dateIso(addDays(todayParts(), 1));
    dom.dateInput.min = dateIso(todayParts());
    rebuildTimeOptions();
    selectTime("08:00", "10:00");
    dom.attendeesInput.value = String(room.min_students);
    dom.purposeInput.value = "";
    clearFeedback();
    updateFormModeUI();
  }

  function readForm() {
    return {
      roomId: Number(dom.roomSelect.value),
      date: dom.dateInput.value,
      startTime: dom.startSelect.value,
      endTime: dom.endSelect.value,
      attendees: Number(dom.attendeesInput.value),
      purpose: dom.purposeInput.value.trim(),
    };
  }

  function fillFromSlot(date, start, end) {
    if (isStudent()) {
      showToast(
        "Tu rol de estudiante solo permite consultar la disponibilidad.",
        "warn",
      );
      return;
    }
    dom.dateInput.value = date;
    selectTime(start, end);
    flashForm();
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
    if (!state.user) return;

    const student = isStudent();
    const moving = state.mode === "move";
    const noRoom = !currentRoom();

    dom.formTitle.textContent = moving ? "Mover reserva" : "Nueva reserva";
    dom.formSubtitle.textContent = moving
      ? "Cambia la fecha y la franja; la reserva conserva su ID."
      : "Completa los datos de la franja.";
    dom.submitBtn.textContent = moving ? "Guardar nuevo horario" : "Reservar";
    dom.exitMove.hidden = !moving;

    dom.roomSelect.disabled = student || moving || noRoom;
    dom.attendeesInput.disabled = student || moving || noRoom;
    dom.purposeInput.disabled = student || moving || noRoom;
    dom.dateInput.disabled = student || noRoom;
    dom.startSelect.disabled = student || noRoom;
    dom.endSelect.disabled = student || noRoom;
    dom.submitBtn.disabled = student || noRoom || state.loading > 0;
    dom.roleNotice.hidden = !student;
    dom.form.classList.toggle("is-readonly", student || noRoom);
  }

  /* ---------------------------------------------------------- *
   * Acciones
   * ---------------------------------------------------------- */

  async function handleSubmit(event) {
    event.preventDefault();
    if (!state.user || isStudent()) return;

    const form = readForm();
    if (
      !form.roomId ||
      !form.date ||
      !form.startTime ||
      !form.endTime ||
      !Number.isInteger(form.attendees) ||
      form.attendees <= 0
    ) {
      showFeedback({
        status: 400,
        code: "validation_error",
        message: "Completa la sala, la fecha, el inicio, el fin y los asistentes.",
      });
      return;
    }

    const start = buildIso(form.date, form.startTime);
    const end = buildIso(form.date, form.endTime);
    if (start >= end) {
      showFeedback({
        status: 422,
        code: "invalid_time_range",
        message: "La hora de fin debe ser posterior a la de inicio.",
      });
      return;
    }

    setLoading(1);
    try {
      if (state.mode === "move") {
        await apiFetch(`/reservations/${state.movingId}/move`, {
          method: "PATCH",
          body: { start, end },
          csrf: true,
        });
        state.mode = "create";
        state.movingId = null;
        await refreshData();
        setFormDefaults();
        showSuccess(200, "Reserva movida", "La reserva conservó su ID.");
        showToast("Reserva movida. Se liberó la franja anterior.", "ok");
      } else {
        await apiFetch("/reservations", {
          method: "POST",
          body: {
            room_id: form.roomId,
            start,
            end,
            attendees: form.attendees,
            purpose: form.purpose || undefined,
          },
          csrf: true,
        });
        await refreshData();
        setFormDefaults();
        showSuccess(201, "Reserva creada", "La API confirmó la reserva con 201.");
        showToast("Reserva creada. La franja quedó ocupada.", "ok");
      }
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        showLogin("Tu sesión expiró. Inicia sesión de nuevo.");
        return;
      }
      if (err instanceof ApiError && err.status === 409) {
        try {
          await refreshData();
        } catch (refreshError) {
          // Si falla el refresco, igual mostramos el error original.
        }
      }
      showFeedback(normalizeError(err));
    } finally {
      setLoading(-1);
    }
  }

  async function startMove(reservation) {
    if (!reservation.can_move) return;

    state.mode = "move";
    state.movingId = reservation.id;
    state.roomId = reservation.room.id;

    let reload = false;
    if (!filteredRooms().some((room) => room.id === reservation.room.id)) {
      state.filters = { building: "", minCapacity: 0 };
      dom.filterBuilding.value = "";
      dom.filterCapacity.value = "";
      reload = true;
    }

    if (reload) {
      await loadAvailabilityOnly();
    } else {
      render();
    }

    dom.dateInput.value = reservation.start.slice(0, 10);
    rebuildTimeOptions();
    if (hasOption(dom.startSelect, timeOf(reservation.start))) {
      dom.startSelect.value = timeOf(reservation.start);
    }
    if (hasOption(dom.endSelect, timeOf(reservation.end))) {
      dom.endSelect.value = timeOf(reservation.end);
    }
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

  async function cancelReservation(reservation) {
    if (!reservation.can_cancel) return;

    const reason = window.prompt(
      `Motivo de la cancelación de ${reservation.room.code} (opcional):`,
      "Cambio de clase",
    );
    if (reason === null) return;

    setLoading(1);
    try {
      await apiFetch(`/reservations/${reservation.id}/cancel`, {
        method: "PATCH",
        body: reason ? { reason } : {},
        csrf: true,
      });
      await refreshData();
      setFormDefaults();
      showSuccess(200, "Reserva cancelada", "La franja volvió a quedar libre.");
      showToast("Reserva cancelada. La franja quedó libre.", "ok");
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        showLogin("Tu sesión expiró. Inicia sesión de nuevo.");
        return;
      }
      showFeedback(normalizeError(err));
    } finally {
      setLoading(-1);
    }
  }

  /* ---------------------------------------------------------- *
   * Feedback y utilidades
   * ---------------------------------------------------------- */

  function showFeedback(result) {
    dom.formFeedback.innerHTML = `
      <div class="alert error">
        <div class="alert-head">
          <span class="status-code">${result.status || "red"}</span>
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

  let toastTimer = null;

  function showToast(message, type) {
    window.clearTimeout(toastTimer);
    dom.toast.textContent = message;
    dom.toast.className = `toast ${type || "info"}`;
    dom.toast.hidden = false;
    toastTimer = window.setTimeout(() => {
      dom.toast.hidden = true;
    }, 4500);
  }

  function setLoading(delta) {
    state.loading = Math.max(0, state.loading + delta);
    const busy = state.loading > 0;
    dom.loadingBar.hidden = !busy;
    document.body.classList.toggle("is-loading", busy);
    if (state.user) updateFormModeUI();
  }

  async function withLoading(task) {
    setLoading(1);
    try {
      return await task();
    } finally {
      setLoading(-1);
    }
  }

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

  function debounce(fn, delay) {
    let timer = null;
    return function debounced(...args) {
      window.clearTimeout(timer);
      timer = window.setTimeout(() => fn.apply(this, args), delay);
    };
  }

  /* ---------------------------------------------------------- *
   * Eventos
   * ---------------------------------------------------------- */

  async function guard(action) {
    try {
      await action();
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        showLogin("Tu sesión expiró. Inicia sesión de nuevo.");
        return;
      }
      showToast(normalizeError(err).message, "warn");
    }
  }

  async function applyFilters() {
    state.filters.building = dom.filterBuilding.value;
    state.filters.minCapacity = Number(dom.filterCapacity.value) || 0;

    if (state.mode === "move") {
      const reservation = state.reservations.find(
        (item) => item.id === state.movingId,
      );
      if (
        reservation &&
        !filteredRooms().some((room) => room.id === reservation.room.id)
      ) {
        exitMoveMode();
        showToast(
          "Saliste de la edición porque los filtros ocultaron la sala.",
          "warn",
        );
      }
    }

    await loadAvailabilityOnly();
  }

  function bindEvents() {
    dom.loginForm.addEventListener("submit", handleLogin);
    dom.logoutBtn.addEventListener("click", handleLogout);

    dom.prevWeek.addEventListener("click", () => {
      state.weekStart = addDays(state.weekStart, -7);
      guard(loadAvailabilityOnly);
    });

    dom.nextWeek.addEventListener("click", () => {
      state.weekStart = addDays(state.weekStart, 7);
      guard(loadAvailabilityOnly);
    });

    dom.thisWeek.addEventListener("click", () => {
      state.weekStart = mondayOf(todayParts());
      guard(loadAvailabilityOnly);
    });

    dom.refreshBtn.addEventListener("click", () => {
      guard(async () => {
        await refreshData();
        showToast("Datos actualizados.", "ok");
      });
    });

    dom.filterBuilding.addEventListener("change", () => guard(applyFilters));
    dom.filterCapacity.addEventListener(
      "input",
      debounce(() => guard(applyFilters), 350),
    );

    dom.roomSelect.addEventListener("change", () => {
      state.roomId = Number(dom.roomSelect.value);
      render();
    });

    dom.startSelect.addEventListener("change", ensureTimeOrder);
    dom.form.addEventListener("submit", handleSubmit);
    dom.exitMove.addEventListener("click", () => {
      exitMoveMode();
      render();
    });

    dom.reservationList.addEventListener("click", (event) => {
      const button = event.target.closest("button[data-action]");
      if (!button) return;
      const id = Number(button.dataset.id);
      const reservation = state.reservations.find((item) => item.id === id);
      if (!reservation) return;
      if (button.dataset.action === "move") guard(() => startMove(reservation));
      if (button.dataset.action === "cancel") cancelReservation(reservation);
    });
  }

  function init() {
    state.weekStart = mondayOf(todayParts());
    dom.dateInput.min = dateIso(todayParts());
    bindEvents();
    boot();
  }

  init();
})();
