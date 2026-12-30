/* EventJach v3 · Web App Interactiva (PWA estática) */
(() => {
  "use strict";

  const DAY_MS = 86400000;
  const CABALLITO = { lat: -34.6186, lng: -58.4365 };
  const STORAGE_KEY = "eventjach_v3_user";
  const THEME_KEY = "eventjach_v3_theme";

  const VIEWS = [
    { id: "cards", label: "Tarjetas" },
    { id: "radar", label: "Radar entradas" },
    { id: "cal", label: "Calendario" },
    { id: "tl", label: "Horizonte 6M" },
    { id: "map", label: "Mapa" },
  ];

  const CAT_COLORS = {
    deportivo: "#059669",
    cine: "#4f46e5",
    teatro: "#e11d48",
    recital: "#d97706",
    eventos: "#7c3aed",
  };

  const STATUS_META = {
    proxima: { label: "Abre pronto / Preventa", short: "Abre pronto" },
    abierta: { label: "Entradas a la venta", short: "A la venta" },
    libre: { label: "Entrada libre / Gratis", short: "Entrada libre" },
    sinver: { label: "Sin confirmar", short: "Sin confirmar" },
    agotada: { label: "Agotado", short: "Agotado" },
  };

  const DEFAULT_TAXONOMY = {
    deportivo: {
      label: "Deportivo",
      subcategories: {
        trail: "Trail / Montaña",
        running: "Running / Calle",
        trekking: "Trekking / Travesías",
        espectador: "Deportes espectador",
      },
    },
    cine: {
      label: "Cine",
      subcategories: {
        independiente: "Independiente / Autor",
        ciclos: "Clásicos / Ciclos",
        festivales_cine: "Festivales de cine",
        aire_libre: "Cineclubs / Aire libre",
      },
    },
    teatro: {
      label: "Teatro",
      subcategories: {
        off: "Off / Independiente",
        comercial: "Comercial / Corrientes",
        publico: "Público / CTBA",
        performance: "Stand-up / Performance",
      },
    },
    recital: {
      label: "Recitales",
      subcategories: {
        main: "Main / Estadios",
        salas: "Salas medianas",
        under: "Under / Clubes",
        jazz_autor: "Jazz / Autor",
      },
    },
    eventos: {
      label: "Festivales, Expos y Eventos",
      subcategories: {
        festival: "Festivales",
        exposicion: "Exposiciones / Museos",
        feria: "Ferias / Cultura",
        especial: "Charlas / Especiales",
      },
    },
  };

  const todayDate = () => {
    const n = new Date();
    return new Date(n.getFullYear(), n.getMonth(), n.getDate());
  };
  const TODAY = todayDate();

  const parseDate = (iso) => {
    if (!iso) return TODAY;
    const [y, m, d] = iso.slice(0, 10).split("-").map(Number);
    return new Date(y, m - 1, d);
  };

  const esc = (str) =>
    String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");

  const safeUrl = (url) => {
    const s = String(url ?? "").trim();
    return /^https?:\/\//i.test(s) ? s : "#";
  };

  const $ = (sel) => document.querySelector(sel);

  // Estado global de la app
  const state = {
    view: "cards",
    period: "all",
    zone: "all",
    access: "all",
    category: "all",
    subcategory: "all",
    sort: "grouped",
    search: "",
    calMonth: new Date(TODAY.getFullYear(), TODAY.getMonth(), 1),
    tlSpan: 186,
    tlGroupByCat: false,
    meta: { generated_at: "", sources: [], stats: {} },
    taxonomy: DEFAULT_TAXONOMY,
    events: [],
    user: loadUserState(),
    leafletMap: null,
    leafletLayer: null,
  };

  function loadUserState() {
    try {
      const raw = JSON.parse(localStorage.getItem(STORAGE_KEY) || "null");
      if (raw && typeof raw === "object") {
        return {
          interested: new Set(Array.isArray(raw.interested) ? raw.interested : []),
          going: new Set(Array.isArray(raw.going) ? raw.going : []),
          hidden: new Set(Array.isArray(raw.hidden) ? raw.hidden : []),
          notes: raw.notes && typeof raw.notes === "object" ? raw.notes : {},
        };
      }
    } catch (_) {}
    return { interested: new Set(), going: new Set(), hidden: new Set(), notes: {} };
  }

  function saveUserState() {
    try {
      localStorage.setItem(
        STORAGE_KEY,
        JSON.stringify({
          interested: [...state.user.interested],
          going: [...state.user.going],
          hidden: [...state.user.hidden],
          notes: state.user.notes,
        })
      );
    } catch (_) {}
  }

  // Tema claro / oscuro
  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    if (saved === "dark" || saved === "light") {
      document.documentElement.setAttribute("data-theme", saved);
    }
    updateThemeIcon();
  }

  function toggleTheme() {
    const current = document.documentElement.getAttribute("data-theme");
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const isDark = current ? current === "dark" : prefersDark;
    const next = isDark ? "light" : "dark";
    document.documentElement.setAttribute("data-theme", next);
    localStorage.setItem(THEME_KEY, next);
    updateThemeIcon();
  }

  function updateThemeIcon() {
    const current = document.documentElement.getAttribute("data-theme");
    const prefersDark = window.matchMedia("(prefers-color-scheme: dark)").matches;
    const isDark = current ? current === "dark" : prefersDark;
    $("#btn-theme").textContent = isDark ? "☀️" : "🌙";
  }

  let toastTimer = null;
  function showToast(msg) {
    const el = $("#toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2300);
  }

  function getWeekendWindow() {
    // Próximo (o actual) bloque viernes-domingo
    const dow = TODAY.getDay(); // 0=dom .. 6=sab
    let friOffset = 5 - dow;
    if (dow === 0) friOffset = -2;
    else if (dow === 6) friOffset = -1;
    const start = new Date(+TODAY + friOffset * DAY_MS);
    const end = new Date(+start + 2 * DAY_MS);
    return { start, end };
  }

  function isNewEvent(ev) {
    if (!ev.first_seen) return false;
    const fs = parseDate(ev.first_seen);
    return (+TODAY - +fs) / DAY_MS <= 7;
  }

  function matchesBaseFilters(ev, { ignoreCategory = false, ignoreSubcat = false } = {}) {
    const isHidden = state.user.hidden.has(ev.id);
    if (state.access === "hidden") {
      if (!isHidden) return false;
    } else if (isHidden) {
      return false;
    }

    // Vigencia
    if (ev._end < TODAY) return false;

    // Horizonte temporal
    if (state.period === "weekend") {
      const { start, end } = getWeekendWindow();
      if (ev._start > end || ev._end < start) return false;
    } else if (state.period === "week") {
      if (ev._start > new Date(+TODAY + 7 * DAY_MS)) return false;
    } else if (state.period === "month") {
      if (ev._start > new Date(+TODAY + 31 * DAY_MS)) return false;
    } else if (state.period === "later") {
      if (ev._start <= new Date(+TODAY + 31 * DAY_MS)) return false;
    }

    // Zona
    if (state.zone === "near") {
      if (!(ev.distance_km <= 5.5)) return false;
    } else if (state.zone !== "all" && ev.zone !== state.zone) {
      return false;
    }

    // Acceso / personal
    if (state.access === "free" && !ev.is_free) return false;
    if (state.access === "abierta" && ev.ticket_status !== "abierta") return false;
    if (state.access === "proxima" && ev.ticket_status !== "proxima") return false;
    if (state.access === "new" && !isNewEvent(ev)) return false;
    if (state.access === "interested" && !state.user.interested.has(ev.id)) return false;
    if (state.access === "going" && !state.user.going.has(ev.id)) return false;

    // Categoría / subcategoría
    if (!ignoreCategory && state.category !== "all" && ev.category !== state.category) return false;
    if (
      !ignoreCategory &&
      !ignoreSubcat &&
      state.category !== "all" &&
      state.subcategory !== "all" &&
      ev.subcategory !== state.subcategory
    ) {
      return false;
    }

    // Texto libre
    const q = state.search.trim().toLowerCase();
    if (q) {
      const hay = `${ev.title} ${ev.subcategory_label} ${ev.venue} ${ev.neighborhood} ${ev.province} ${ev.zone} ${ev.description} ${(ev.tags || []).join(" ")} ${state.user.notes[ev.id] || ""}`.toLowerCase();
      if (!hay.includes(q)) return false;
    }

    return true;
  }

  function getFilteredEvents() {
    const items = state.events.filter((ev) => matchesBaseFilters(ev));
    if (state.sort === "distance") {
      items.sort((a, b) => a.distance_km - b.distance_km || a._start - b._start);
    } else {
      items.sort((a, b) => a._start - b._start || a.distance_km - b.distance_km);
    }
    return items;
  }

  function hasActiveFilters() {
    return (
      state.period !== "all" ||
      state.zone !== "all" ||
      state.access !== "all" ||
      state.category !== "all" ||
      state.subcategory !== "all" ||
      state.search.trim() !== ""
    );
  }

  // Exportación a Google Calendar y .ics
  function toCalStamp(iso) {
    return iso.slice(0, 10).replace(/-/g, "");
  }

  function nextDayStamp(iso) {
    const d = parseDate(iso);
    const next = new Date(+d + DAY_MS);
    const y = next.getFullYear();
    const m = String(next.getMonth() + 1).padStart(2, "0");
    const day = String(next.getDate()).padStart(2, "0");
    return `${y}${m}${day}`;
  }

  function buildGoogleCalendarUrl(ev) {
    const dates = `${toCalStamp(ev.start_date)}/${nextDayStamp(ev.end_date || ev.start_date)}`;
    const details = `${ev.description || ""}\n\nEntradas / Info: ${ev.url}`.trim();
    const params = new URLSearchParams({
      action: "TEMPLATE",
      text: ev.title,
      dates,
      location: ev.venue,
      details,
    });
    return `https://calendar.google.com/calendar/render?${params.toString()}`;
  }

  function downloadICS(ev) {
    const cleanIcs = (s) =>
      String(s || "")
        .replace(/\\/g, "\\\\")
        .replace(/\n/g, "\\n")
        .replace(/,/g, "\\,")
        .replace(/;/g, "\\;");
    const ics = [
      "BEGIN:VCALENDAR",
      "VERSION:2.0",
      "PRODID:-//EventJach v3//ES",
      "BEGIN:VEVENT",
      `UID:${ev.id}@eventjach`,
      `DTSTART;VALUE=DATE:${toCalStamp(ev.start_date)}`,
      `DTEND;VALUE=DATE:${nextDayStamp(ev.end_date || ev.start_date)}`,
      `SUMMARY:${cleanIcs(ev.title)}`,
      `LOCATION:${cleanIcs(ev.venue)}`,
      `DESCRIPTION:${cleanIcs((ev.description || "") + "\n" + ev.url)}`,
      `URL:${ev.url}`,
      "END:VEVENT",
      "END:VCALENDAR",
    ].join("\r\n");

    const blob = new Blob([ics], { type: "text/calendar;charset=utf-8" });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `${ev.id}.ics`;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    showToast("Archivo .ics descargado");
  }

  function buildWhatsAppUrl(ev) {
    const msg = `${ev.title}\n📅 ${ev.date_label}\n📍 ${ev.venue}\n🎟 ${ev.price_label}\n🔗 ${ev.url}`;
    return `https://wa.me/?text=${encodeURIComponent(msg)}`;
  }

  // Render KPIs y Controles
  function renderHeaderStats() {
    const activeEvents = state.events.filter((e) => e._end >= TODAY && !state.user.hidden.has(e.id));
    const { start, end } = getWeekendWindow();
    const weekendCount = activeEvents.filter((e) => e._start <= end && e._end >= start && e.zone !== "Interior").length;
    const upcomingCount = activeEvents.filter((e) => e.ticket_status === "proxima").length;
    const newCount = activeEvents.filter(isNewEvent).length;
    const mineCount = new Set([...state.user.interested, ...state.user.going]).size;

    $("#stat-weekend").textContent = weekendCount;
    $("#stat-upcoming").textContent = upcomingCount;
    $("#stat-new").textContent = newCount;
    $("#stat-mine").textContent = mineCount;

    const ok = state.meta.stats?.sources_ok ?? state.meta.sources?.length ?? 0;
    const tot = state.meta.stats?.sources_total ?? state.meta.sources?.length ?? 0;
    $("#btn-sources").textContent = `${ok}/${tot} fuentes OK · ${activeEvents.length} eventos`;
    const dt = state.meta.generated_at ? new Date(state.meta.generated_at).toLocaleString("es-AR", { dateStyle: "medium", timeStyle: "short" }) : "";
    const dtShort = state.meta.generated_at ? new Date(state.meta.generated_at).toLocaleDateString("es-AR", { day: "numeric", month: "short" }) : "";
    $("#chip-updated").textContent = dtShort ? `· Act. ${dtShort}` : "";
    $("#footer-meta").textContent = dt ? `Última actualización: ${dt}` : "";
  }

  function renderTabsAndPills() {
    $("#view-tabs").innerHTML = VIEWS.map(
      (v) =>
        `<button type="button" role="tab" aria-selected="${state.view === v.id}" class="${state.view === v.id ? "active" : ""}" data-view="${v.id}">${esc(v.label)}</button>`
    ).join("");

    const baseNoCat = state.events.filter((e) => matchesBaseFilters(e, { ignoreCategory: true }));
    const catEntries = Object.entries(state.taxonomy);
    const pills = [
      `<button type="button" class="pill ${state.category === "all" ? "active" : ""}" data-cat="all">Todas <span class="cnt">${baseNoCat.length}</span></button>`,
      ...catEntries.map(([id, meta]) => {
        const count = baseNoCat.filter((e) => e.category === id).length;
        return `<button type="button" class="pill ${state.category === id ? "active" : ""}" data-cat="${id}" style="--c:${CAT_COLORS[id]}"><span class="dot"></span>${esc(meta.label)} <span class="cnt">${count}</span></button>`;
      }),
    ];
    $("#cat-pills").innerHTML = pills.join("");

    // Fila de subcategorías dinámica
    const subWrap = $("#subcat-pills");
    if (state.category !== "all" && state.taxonomy[state.category]) {
      const baseCat = state.events.filter((e) => matchesBaseFilters(e, { ignoreSubcat: true }));
      const subs = Object.entries(state.taxonomy[state.category].subcategories);
      subWrap.innerHTML = [
        `<button type="button" class="sub-pill ${state.subcategory === "all" ? "active" : ""}" data-sub="all">Todos (${baseCat.length})</button>`,
        ...subs.map(([sid, label]) => {
          const cnt = baseCat.filter((e) => e.subcategory === sid).length;
          return `<button type="button" class="sub-pill ${state.subcategory === sid ? "active" : ""}" data-sub="${sid}">${esc(label)} (${cnt})</button>`;
        }),
      ].join("");
      subWrap.classList.remove("hidden");
    } else {
      subWrap.classList.add("hidden");
    }

    $("#btn-reset").classList.toggle("hidden", !hasActiveFilters());
    $("#btn-clear-search").classList.toggle("hidden", !state.search);
    $("#sort-by").classList.toggle("hidden", state.view !== "cards");
  }

  // Tarjeta individual
  function renderCard(ev) {
    const color = CAT_COLORS[ev.category] || "#4f46e5";
    const catLabel = state.taxonomy[ev.category]?.label || ev.category;
    const st = STATUS_META[ev.ticket_status] || STATUS_META.sinver;
    const isStar = state.user.interested.has(ev.id);
    const isGoing = state.user.going.has(ev.id);
    const isHidden = state.user.hidden.has(ev.id);
    const note = state.user.notes[ev.id] || "";
    const showDist = ev.zone !== "Interior" && typeof ev.distance_km === "number";

    return `
      <article class="card" style="--c:${color}">
        <div>
          <div class="card-top">
            <div class="badges">
              <span class="badge badge-cat">${esc(catLabel)}</span>
              <span class="badge">${esc(ev.subcategory_label)}</span>
              <span class="badge badge-st-${ev.ticket_status}">${esc(st.short)}</span>
              ${isNewEvent(ev) ? `<span class="badge badge-new">NUEVO</span>` : ""}
            </div>
            <div class="user-actions">
              <button type="button" class="act-ico ${isStar ? "on-star" : ""}" data-star="${ev.id}" title="Me interesa">${isStar ? "★" : "☆"}</button>
              <button type="button" class="act-ico ${isGoing ? "on-going" : ""}" data-going="${ev.id}" title="Voy / Tengo entrada">🎟</button>
              <button type="button" class="act-ico ${isHidden ? "on-hide" : ""}" data-hide="${ev.id}" title="${isHidden ? "Restaurar evento" : "Ocultar evento"}">${isHidden ? "↺" : "✕"}</button>
            </div>
          </div>

          <h3>${esc(ev.title)}</h3>

          <div class="card-meta">
            <div><span>📅</span> <strong>${esc(ev.date_label)}</strong></div>
            <div>
              <span>📍</span>
              <span>${esc(ev.venue)} ${showDist ? `<span class="dist-tag">· ${ev.distance_km} km</span>` : `<span class="dist-tag">· ${esc(ev.province)}</span>`}</span>
            </div>
            <div><span>🎟</span> <span>${esc(ev.price_label)}</span></div>
            ${ev.sale_opens ? `<div><span>⏰</span> <strong>Abre: ${esc(ev.sale_opens)}</strong></div>` : ""}
          </div>

          ${ev.description ? `<p class="card-desc">${esc(ev.description)}</p>` : ""}
          ${note ? `<div class="card-note-preview">📝 ${esc(note)}</div>` : ""}
        </div>

        <div class="card-foot">
          <button type="button" class="btn-detail" data-open="${ev.id}">Detalle &amp; Calendario</button>
          <a class="btn-link" href="${safeUrl(ev.url)}" target="_blank" rel="noopener noreferrer">Sitio / Entradas ↗</a>
        </div>
      </article>
    `;
  }

  // Vista 1: Tarjetas
  function renderCardsView(items) {
    if (state.sort === "grouped" && state.category === "all") {
      return Object.entries(state.taxonomy)
        .map(([cid, meta]) => {
          const group = items.filter((e) => e.category === cid);
          if (!group.length) return "";
          return `
            <section class="cat-section">
              <div class="section-head">
                <h2><span class="swatch" style="--c:${CAT_COLORS[cid]}"></span>${esc(meta.label)}</h2>
                <span class="badge">${group.length}</span>
              </div>
              <div class="cards-grid">${group.map(renderCard).join("")}</div>
            </section>
          `;
        })
        .join("");
    }
    return `<div class="cards-grid">${items.map(renderCard).join("")}</div>`;
  }

  // Vista 2: Radar de entradas (Kanban)
  function renderRadarView(items) {
    const cols = ["proxima", "abierta", "libre", "sinver", "agotada"].filter(
      (k) => k === "proxima" || k === "abierta" || k === "libre" || items.some((e) => e.ticket_status === k)
    );
    return `<div class="radar-grid">${cols
      .map((k) => {
        const subset = items.filter((e) => e.ticket_status === k);
        return `
          <section class="radar-col">
            <h3><span>${esc(STATUS_META[k].label)}</span> <span class="badge">${subset.length}</span></h3>
            ${subset.length ? subset.map(renderCard).join("") : `<p style="color:var(--muted);font-size:12.5px;margin:4px 0">Sin eventos en esta columna.</p>`}
          </section>
        `;
      })
      .join("")}</div>`;
  }

  // Vista 3: Calendario mensual limpio (separa exposiciones largas en banda superior)
  function renderCalendarView(items) {
    const y = state.calMonth.getFullYear();
    const m = state.calMonth.getMonth();
    const monthStart = new Date(y, m, 1);
    const monthEnd = new Date(y, m + 1, 0);
    const monthLabel = monthStart.toLocaleDateString("es-AR", { month: "long", year: "numeric" });

    const longRunning = items.filter(
      (e) => e.is_long_running && e._start <= monthEnd && e._end >= monthStart
    );
    const punctual = items.filter((e) => !e.is_long_running);

    const offset = (monthStart.getDay() + 6) % 7; // Lunes=0
    const daysInMonth = monthEnd.getDate();
    const totalCells = Math.ceil((offset + daysInMonth) / 7) * 7;

    let cellsHtml = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"]
      .map((d) => `<div class="cal-dow">${d}</div>`)
      .join("");

    for (let i = 0; i < totalCells; i++) {
      const d = new Date(y, m, i - offset + 1);
      const iso = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
      const dayEvents = punctual.filter((e) => e._start <= d && e._end >= d);
      const isOut = d.getMonth() !== m;
      const isToday = +d === +TODAY;

      cellsHtml += `
        <div class="cal-cell ${isOut ? "out" : ""} ${isToday ? "today" : ""}">
          <div class="cal-day-num">
            <span>${d.getDate()}</span>
            ${dayEvents.length ? `<span>${dayEvents.length}</span>` : ""}
          </div>
          ${dayEvents
            .slice(0, 3)
            .map(
              (ev) =>
                `<button type="button" class="cal-chip" style="--c:${CAT_COLORS[ev.category]}" data-open="${ev.id}" title="${esc(ev.title)}">${esc(ev.title)}</button>`
            )
            .join("")}
          ${
            dayEvents.length > 3
              ? `<button type="button" class="cal-more" data-day="${iso}">+${dayEvents.length - 3} más</button>`
              : ""
          }
        </div>
      `;
    }

    const longBand = longRunning.length
      ? `
        <details class="long-running-band" open>
          <summary>🏛 Exposiciones y temporadas vigentes en ${esc(monthLabel)} (${longRunning.length})</summary>
          <div class="long-chips">
            ${longRunning
              .map(
                (ev) =>
                  `<button type="button" class="cal-chip" style="--c:${CAT_COLORS[ev.category]};padding:4px 9px;font-size:11.5px" data-open="${ev.id}">${esc(ev.title)}</button>`
              )
              .join("")}
          </div>
        </details>
      `
      : "";

    return `
      <div class="cal-toolbar">
        <div class="cal-nav">
          <button type="button" data-cal-step="-1" aria-label="Mes anterior">‹</button>
          <strong>${esc(monthLabel)}</strong>
          <button type="button" data-cal-step="1" aria-label="Mes siguiente">›</button>
        </div>
        <button type="button" class="btn-secondary" data-cal-today="1">Ir a hoy</button>
      </div>
      ${longBand}
      <div class="cal-grid">${cellsHtml}</div>
    `;
  }

  // Vista 4: Línea de tiempo (Horizonte 6 meses con zoom)
  function renderTimelineView(items) {
    const span = state.tlSpan;
    const endTs = +TODAY + span * DAY_MS;
    const pos = (d) => ((+d - +TODAY) / DAY_MS / span) * 100;

    const months = [];
    for (
      let m = new Date(TODAY.getFullYear(), TODAY.getMonth() + 1, 1);
      +m < endTs;
      m = new Date(m.getFullYear(), m.getMonth() + 1, 1)
    ) {
      months.push(m);
    }

    const lines = months.map((m) => `<span class="tl-line" style="left:${pos(m)}%"></span>`).join("");
    const headers = `<span class="tl-month" style="left:0">${TODAY.toLocaleDateString("es-AR", { month: "short" })}</span>` +
      months
        .map(
          (m) =>
            `<span class="tl-month" style="left:${pos(m)}%">${m.toLocaleDateString("es-AR", { month: "short", year: "2-digit" })}</span>`
        )
        .join("");

    let visible = items.filter((e) => +e._start < endTs);
    if (state.tlGroupByCat) {
      const order = Object.keys(state.taxonomy);
      visible = [...visible].sort(
        (a, b) => order.indexOf(a.category) - order.indexOf(b.category) || a._start - b._start
      );
    }

    const rows = visible
      .map((ev) => {
        const left = Math.max(0, pos(ev._start));
        const durDays = Math.max(1, (ev._end - ev._start) / DAY_MS + 1);
        const width = Math.max(1.8, Math.min(100 - left, (durDays / span) * 100));
        return `
          <div class="tl-row">
            <button type="button" class="tl-label" data-open="${ev.id}">
              ${esc(ev.title)}
              <small>${esc(ev.date_label)} · ${esc(ev.neighborhood)}</small>
            </button>
            <div class="tl-track">
              ${lines}
              <button
                type="button"
                class="tl-bar"
                data-open="${ev.id}"
                style="left:${left}%;width:${width}%;--c:${CAT_COLORS[ev.category]}"
                title="${esc(ev.title)} (${esc(ev.date_label)})"
              ></button>
            </div>
          </div>
        `;
      })
      .join("");

    return `
      <div class="tl-controls">
        <div class="tl-zoom">
          <button type="button" class="${span === 31 ? "active" : ""}" data-tl-span="31">1 Mes</button>
          <button type="button" class="${span === 93 ? "active" : ""}" data-tl-span="93">3 Meses</button>
          <button type="button" class="${span === 186 ? "active" : ""}" data-tl-span="186">6 Meses</button>
        </div>
        <button type="button" class="btn-secondary" data-tl-group="1">
          ${state.tlGroupByCat ? "Orden: Por categoría ✓" : "Orden: Cronológico"}
        </button>
      </div>
      <div class="tl-wrap">
        <div class="tl-table">
          <div class="tl-row tl-head">
            <div style="padding:7px 10px">Evento (${visible.length})</div>
            <div class="tl-track">${lines}${headers}</div>
          </div>
          ${rows}
        </div>
      </div>
    `;
  }

  // Vista 5: Mapa Interactivo (Leaflet + OpenStreetMap)
  function renderMapShell(items) {
    const sorted = [...items].sort((a, b) => a.distance_km - b.distance_km || a._start - b._start);
    return `
      <div class="map-shell">
        <div class="map-pane">
          <div class="map-presets">
            <div style="display:flex;gap:6px;flex-wrap:wrap">
              <button type="button" data-map-focus="caballito">📍 Caballito / CABA</button>
              <button type="button" data-map-focus="amba">🗺 AMBA / Zona Norte</button>
              <button type="button" data-map-focus="argentina">🇦🇷 Toda Argentina</button>
            </div>
            <span style="font-size:11.5px;color:var(--muted)">Círculo = 5 km desde Caballito</span>
          </div>
          <div id="leaflet-map"></div>
        </div>
        <aside class="map-list" aria-label="Eventos ordenados por distancia desde Caballito">
          <strong style="font-size:13px">Ordenados por distancia desde Caballito (${sorted.length})</strong>
          ${sorted
            .map(
              (ev) => `
              <button type="button" class="map-item" style="--c:${CAT_COLORS[ev.category]}" data-map-pan="${ev.id}">
                <strong>${esc(ev.title)}</strong>
                <small>📅 ${esc(ev.date_label)} · 📍 ${esc(ev.venue)} (${ev.distance_km} km)</small>
              </button>
            `
            )
            .join("")}
        </aside>
      </div>
    `;
  }

  function mountLeafletMap(items) {
    const el = $("#leaflet-map");
    if (!el) return;
    if (typeof window.L === "undefined") {
      el.innerHTML = `<div class="empty-box" style="margin:40px auto">Mapa interactivo requiere conexión a internet (OpenStreetMap). Podés consultar la lista por distancia a la derecha.</div>`;
      return;
    }

    if (state.leafletMap) {
      state.leafletMap.remove();
      state.leafletMap = null;
    }

    const L = window.L;
    const map = L.map(el, { scrollWheelZoom: true }).setView([CABALLITO.lat, CABALLITO.lng], 12);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap",
      maxZoom: 18,
    }).addTo(map);

    // Referencia Caballito + radio 5 km
    L.circle([CABALLITO.lat, CABALLITO.lng], {
      radius: 5000,
      color: "#4f46e5",
      fillColor: "#4f46e5",
      fillOpacity: 0.06,
      weight: 1.5,
      dashArray: "5 5",
    }).addTo(map);

    L.circleMarker([CABALLITO.lat, CABALLITO.lng], {
      radius: 7,
      color: "#fff",
      weight: 2,
      fillColor: "#0f172a",
      fillOpacity: 1,
    })
      .bindPopup("<strong>Tu base: Caballito</strong><br>Referencia de cercanía")
      .addTo(map);

    const group = L.layerGroup().addTo(map);
    state.leafletMarkers = new Map();

    // Agrupar eventos por coordenada real exacta (sin jitter artificial)
    const clusters = new Map();
    items.forEach((ev) => {
      if (typeof ev.lat !== "number" || typeof ev.lng !== "number") return;
      const key = `${ev.lat.toFixed(4)},${ev.lng.toFixed(4)}`;
      if (!clusters.has(key)) {
        clusters.set(key, { lat: ev.lat, lng: ev.lng, events: [] });
      }
      clusters.get(key).events.push(ev);
    });

    clusters.forEach((cluster, key) => {
      const evs = cluster.events.sort((a, b) => a._start - b._start);
      const count = evs.length;
      const cats = [...new Set(evs.map((e) => e.category))];
      const mainColor = cats.length === 1 ? CAT_COLORS[cats[0]] || "#4f46e5" : "#4f46e5";
      const primary = evs[0];
      const precisionTxt =
        primary.geo_precision === "venue"
          ? "📍 Dirección exacta"
          : primary.geo_precision === "neighborhood"
          ? "📌 Zona / Barrio aproximado"
          : primary.geo_precision === "city"
          ? "🏙 Ciudad / Localidad"
          : "⚠ Ubicación genérica (sede a confirmar)";

      let marker;
      if (count === 1) {
        marker = L.circleMarker([cluster.lat, cluster.lng], {
          radius: 8,
          color: "#ffffff",
          weight: 2,
          fillColor: mainColor,
          fillOpacity: 0.95,
        });
        marker.bindPopup(`
          <div class="map-popup">
            <div class="map-popup-cat" style="color:${mainColor}">${esc(state.taxonomy[primary.category]?.label || primary.category)} · ${esc(primary.subcategory_label)}</div>
            <strong class="map-popup-title">${esc(primary.title)}</strong>
            <div class="map-popup-meta">📅 ${esc(primary.date_label)}<br>📍 ${esc(primary.venue)}<br><span style="opacity:.8">${precisionTxt}</span></div>
            <button type="button" class="map-popup-btn" data-open="${primary.id}">Ver detalle &amp; entradas</button>
          </div>
        `);
      } else {
        const size = count >= 20 ? 34 : count >= 10 ? 30 : 26;
        const icon = L.divIcon({
          className: "map-cluster-wrap",
          html: `<div class="map-cluster-pin" style="width:${size}px;height:${size}px;background:${mainColor}">${count}</div>`,
          iconSize: [size, size],
          iconAnchor: [size / 2, size / 2],
        });
        marker = L.marker([cluster.lat, cluster.lng], { icon });

        const listRows = evs
          .slice(0, 25)
          .map(
            (ev) => `
            <button type="button" class="map-popup-row" data-open="${ev.id}">
              <span class="map-popup-dot" style="background:${CAT_COLORS[ev.category]}"></span>
              <span>
                <strong>${esc(ev.title)}</strong>
                <small>📅 ${esc(ev.date_label)} · 🎟 ${esc(ev.price_label)}</small>
              </span>
            </button>
          `
          )
          .join("");
        const extra = count > 25 ? `<div class="map-popup-extra">+${count - 25} eventos más en esta sede (usá el buscador para filtrar)</div>` : "";

        marker.bindPopup(
          `
          <div class="map-popup map-popup-multi">
            <div class="map-popup-head">
              <strong>${esc(primary.venue)}</strong>
              <small>${count} eventos en esta dirección · ${precisionTxt}</small>
            </div>
            <div class="map-popup-list">${listRows}${extra}</div>
          </div>
        `,
          { maxWidth: 310 }
        );
      }

      marker.addTo(group);
      state.leafletMarkers.set(key, marker);
    });

    if (state.zone === "Interior") {
      map.setView([-36.5, -65.0], 5);
    } else if (state.zone === "AMBA / Zona Norte") {
      map.setView([-34.48, -58.55], 11);
    }

    state.leafletMap = map;
    state.leafletLayer = group;
  }

  // Render principal
  function render() {
    renderHeaderStats();
    renderTabsAndPills();

    const items = getFilteredEvents();
    const zoneTxt = state.zone === "near" ? "Cerca de Caballito (< 5 km)" : state.zone === "all" ? "Todas las zonas" : state.zone;
    $("#status-banner").innerHTML = `
      <span>Mostrando <strong>${items.length}</strong> de ${state.events.length} eventos · Zona: <strong>${esc(zoneTxt)}</strong></span>
      <span>Tip: tocá <strong>☆</strong> (Me interesa), <strong>🎟</strong> (Voy) o <strong>✕</strong> (Ocultar) para curar tu propia agenda.</span>
    `;

    const out = $("#view-output");
    if (!items.length) {
      out.innerHTML = `
        <div class="empty-box">
          <h2 style="margin:0 0 6px;font-size:17px">No hay eventos con esos filtros</h2>
          <p style="margin:0 0 14px;color:var(--muted);font-size:13px">Probá ampliar el horizonte temporal, cambiar la zona o limpiar la búsqueda.</p>
          <button type="button" class="btn-primary" id="btn-empty-reset">Restablecer filtros</button>
        </div>
      `;
      return;
    }

    if (state.view === "cards") out.innerHTML = renderCardsView(items);
    else if (state.view === "radar") out.innerHTML = renderRadarView(items);
    else if (state.view === "cal") out.innerHTML = renderCalendarView(items);
    else if (state.view === "tl") out.innerHTML = renderTimelineView(items);
    else if (state.view === "map") {
      out.innerHTML = renderMapShell(items);
      mountLeafletMap(items);
    }
  }

  // Modal de detalle del evento
  function openEventDialog(id) {
    const ev = state.events.find((x) => x.id === id);
    if (!ev) return;
    const color = CAT_COLORS[ev.category] || "#4f46e5";
    const st = STATUS_META[ev.ticket_status] || STATUS_META.sinver;
    const isStar = state.user.interested.has(ev.id);
    const isGoing = state.user.going.has(ev.id);
    const note = state.user.notes[ev.id] || "";

    const dlg = $("#event-dialog");
    dlg.innerHTML = `
      <div class="dlg-head">
        <div>
          <div class="badges">
            <span class="badge badge-cat" style="--c:${color}">${esc(state.taxonomy[ev.category]?.label || ev.category)}</span>
            <span class="badge">${esc(ev.subcategory_label)}</span>
            <span class="badge badge-st-${ev.ticket_status}">${esc(st.label)}</span>
          </div>
          <h2 id="dlg-title">${esc(ev.title)}</h2>
        </div>
        <button type="button" class="act-ico" data-close-dlg="event-dialog" aria-label="Cerrar">✕</button>
      </div>
      <div class="dlg-body">
        ${ev.description ? `<p style="margin:0;line-height:1.55">${esc(ev.description)}</p>` : ""}
        <div class="dlg-info-box">
          <div><strong>📅 Fecha:</strong> ${esc(ev.date_label)}</div>
          <div><strong>📍 Sede:</strong> ${esc(ev.venue)} (${esc(ev.zone)} · ${ev.distance_km} km de Caballito)</div>
          <div><strong>🎟 Acceso / Precio:</strong> ${esc(ev.price_label)}</div>
          ${ev.sale_opens ? `<div><strong>⏰ Apertura de entradas:</strong> ${esc(ev.sale_opens)}</div>` : ""}
          <div><strong>🔎 Fuente:</strong> ${esc(ev.source_label)} · Verificado el ${esc(ev.last_verified)}</div>
          ${ev.notes ? `<div style="color:#d97706"><strong>⚠ Nota:</strong> ${esc(ev.notes)}</div>` : ""}
        </div>

        <div style="display:flex;gap:8px;flex-wrap:wrap">
          <button type="button" class="btn-secondary" data-dlg-star="${ev.id}">${isStar ? "★ En Me interesa" : "☆ Me interesa"}</button>
          <button type="button" class="btn-secondary" data-dlg-going="${ev.id}">${isGoing ? "🎟 Confirmado (Voy)" : "🎟 Marcar Voy"}</button>
          <a class="btn-secondary" href="${buildGoogleCalendarUrl(ev)}" target="_blank" rel="noopener noreferrer">+ Google Calendar</a>
          <button type="button" class="btn-secondary" data-ics="${ev.id}">⬇ .ics</button>
          <a class="btn-secondary" href="${buildWhatsAppUrl(ev)}" target="_blank" rel="noopener noreferrer">Compartir WhatsApp</a>
        </div>

        <div>
          <label for="dlg-note-input" style="font-size:12px;font-weight:700;color:var(--muted);display:block;margin-bottom:4px">Nota personal (se guarda en este dispositivo)</label>
          <textarea id="dlg-note-input" class="dlg-note" data-note-id="${ev.id}" placeholder="Ej: ir con amigos, sacar pasajes antes de febrero…">${esc(note)}</textarea>
        </div>
      </div>
      <div class="dlg-foot">
        <button type="button" class="btn-secondary" data-close-dlg="event-dialog">Cerrar</button>
        <a class="btn-primary" href="${safeUrl(ev.url)}" target="_blank" rel="noopener noreferrer">Ir al sitio / Entradas ↗</a>
      </div>
    `;
    dlg.showModal();
  }

  // Modal de un día específico (Calendario +N más)
  function openDayDialog(iso) {
    const d = parseDate(iso);
    const items = getFilteredEvents().filter((e) => !e.is_long_running && e._start <= d && e._end >= d);
    const label = d.toLocaleDateString("es-AR", { weekday: "long", day: "numeric", month: "long", year: "numeric" });
    const dlg = $("#day-dialog");
    dlg.innerHTML = `
      <div class="dlg-head">
        <div>
          <div class="eyebrow">Agenda del día</div>
          <h2 id="day-title" style="text-transform:capitalize">${esc(label)}</h2>
        </div>
        <button type="button" class="act-ico" data-close-dlg="day-dialog" aria-label="Cerrar">✕</button>
      </div>
      <div class="dlg-body">
        ${items
          .map(
            (ev) => `
          <button type="button" class="map-item" style="--c:${CAT_COLORS[ev.category]}" data-open-from-day="${ev.id}">
            <strong>${esc(ev.title)}</strong>
            <small>${esc(state.taxonomy[ev.category]?.label)} · 📍 ${esc(ev.venue)} · 🎟 ${esc(ev.price_label)}</small>
          </button>
        `
          )
          .join("")}
      </div>
      <div class="dlg-foot">
        <button type="button" class="btn-secondary" data-close-dlg="day-dialog">Cerrar</button>
      </div>
    `;
    dlg.showModal();
  }

  // Modal Mi Agenda y Respaldo
  function openMineDialog() {
    const goingList = state.events.filter((e) => state.user.going.has(e.id));
    const starList = state.events.filter((e) => state.user.interested.has(e.id) && !state.user.going.has(e.id));
    const hiddenCount = state.user.hidden.size;

    const renderMini = (list, emptyTxt) =>
      list.length
        ? list
            .map(
              (ev) => `
            <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;padding:7px 9px;border:1px solid var(--border);border-radius:9px">
              <div>
                <strong style="font-size:13px">${esc(ev.title)}</strong>
                <div style="font-size:11.5px;color:var(--muted)">📅 ${esc(ev.date_label)} · 📍 ${esc(ev.venue)}</div>
              </div>
              <button type="button" class="btn-secondary" data-open-from-mine="${ev.id}">Ver</button>
            </div>
          `
            )
            .join("")
        : `<p style="margin:0;color:var(--muted);font-size:12.5px">${emptyTxt}</p>`;

    const backupJson = JSON.stringify({
      interested: [...state.user.interested],
      going: [...state.user.going],
      hidden: [...state.user.hidden],
      notes: state.user.notes,
    });

    const dlg = $("#mine-dialog");
    dlg.innerHTML = `
      <div class="dlg-head">
        <div>
          <div class="eyebrow">Planificador personal</div>
          <h2 id="mine-title">Mi Agenda &amp; Respaldo</h2>
        </div>
        <button type="button" class="act-ico" data-close-dlg="mine-dialog" aria-label="Cerrar">✕</button>
      </div>
      <div class="dlg-body">
        <h3 style="margin:0;font-size:14px">🎟 Confirmados / Voy (${goingList.length})</h3>
        ${renderMini(goingList, "Todavía no marcaste eventos con entrada confirmada.")}

        <h3 style="margin:8px 0 0;font-size:14px">★ Me interesa (${starList.length})</h3>
        ${renderMini(starList, "Marcá eventos con ☆ para seguirlos acá.")}

        <div style="display:flex;gap:8px;flex-wrap:wrap;padding-top:6px;border-top:1px solid var(--border)">
          <button type="button" class="btn-primary" id="btn-copy-mine-txt">Copiar lista con enlaces</button>
          <button type="button" class="btn-secondary" id="btn-copy-backup">Copiar código respaldo</button>
          ${hiddenCount ? `<button type="button" class="btn-secondary" id="btn-unhide-all">Restaurar ${hiddenCount} ocultos</button>` : ""}
        </div>

        <div style="padding-top:8px;border-top:1px solid var(--border)">
          <label for="mine-import-box" style="font-size:12px;font-weight:700;color:var(--muted);display:block;margin-bottom:4px">Importar respaldo desde otro dispositivo</label>
          <textarea id="mine-import-box" class="dlg-note" placeholder='Pegá el JSON de respaldo aquí'>${esc(backupJson)}</textarea>
          <button type="button" class="btn-secondary" id="btn-import-backup" style="margin-top:6px">Aplicar respaldo</button>
        </div>
      </div>
      <div class="dlg-foot">
        <button type="button" class="btn-secondary" data-close-dlg="mine-dialog">Cerrar</button>
      </div>
    `;
    dlg.showModal();
  }

  // Modal de fuentes y frescura
  function openSourcesDialog() {
    const rows = (state.meta.sources || [])
      .map(
        (s) => {
          const badgeCls =
            s.status === "ok"
              ? "badge-st-abierta"
              : s.status === "cached"
              ? "badge-st-proxima"
              : "badge-st-agotada";
          const label = s.status === "cached" ? "CONSERVADO" : s.status.toUpperCase();
          return `
        <tr>
          <td><strong>${esc(s.name)}</strong></td>
          <td><span class="badge ${badgeCls}" title="${esc(s.error || "")}">${esc(label)}</span></td>
          <td>${s.raw_count}</td>
        </tr>
      `;
        }
      )
      .join("");

    const dlg = $("#sources-dialog");
    dlg.innerHTML = `
      <div class="dlg-head">
        <div>
          <div class="eyebrow">Pipeline de recolección</div>
          <h2 id="src-title">Fuentes de datos activas</h2>
        </div>
        <button type="button" class="act-ico" data-close-dlg="sources-dialog" aria-label="Cerrar">✕</button>
      </div>
      <div class="dlg-body">
        <p style="margin:0;font-size:13px;color:var(--muted)">
          Última ejecución: <strong>${esc(state.meta.generated_at || "N/D")}</strong> · Total deduplicado vigente (6 meses): <strong>${state.events.length}</strong> eventos.
        </p>
        <table class="src-table">
          <thead><tr><th>Fuente</th><th>Estado</th><th>Eventos crudos</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
        <div class="dlg-info-box" style="font-size:12.5px">
          <strong>Cómo actualizar los datos en tu PC:</strong>
          <div>Hacé doble clic en <code>v3/actualizar.bat</code> (o ejecutá <code>python v3/pipeline/run_pipeline.py</code>) y luego tocá <strong>Recargar datos</strong> abajo.</div>
        </div>
      </div>
      <div class="dlg-foot">
        <button type="button" class="btn-secondary" id="btn-reload-json">⟳ Recargar events.json</button>
        <button type="button" class="btn-primary" data-close-dlg="sources-dialog">Cerrar</button>
      </div>
    `;
    dlg.showModal();
  }

  // Modal de ayuda: cómo actualizar la data
  function openHelpDialog() {
    const dt = state.meta.generated_at
      ? new Date(state.meta.generated_at).toLocaleString("es-AR", { dateStyle: "medium", timeStyle: "short" })
      : "Sin fecha";
    const ok = state.meta.stats?.sources_ok ?? 0;
    const tot = state.meta.stats?.sources_total ?? 0;

    const dlg = $("#help-dialog");
    dlg.innerHTML = `
      <div class="dlg-head">
        <div>
          <div class="eyebrow">Guía rápida</div>
          <h2 id="help-title">Cómo actualizar los datos</h2>
        </div>
        <button type="button" class="act-ico" data-close-dlg="help-dialog" aria-label="Cerrar">✕</button>
      </div>
      <div class="dlg-body">
        <p style="margin:0;font-size:13px;color:var(--muted)">
          Última actualización cargada: <strong>${esc(dt)}</strong> (${ok}/${tot} fuentes · ${state.events.length} eventos vigentes).
        </p>

        <div class="help-grid">
          <div class="help-card">
            <h3>📱 Online / Celular (Automático)</h3>
            <p style="margin:0;color:var(--muted)">
              Se actualiza <strong>sola</strong> todos los <strong>lunes y jueves</strong>. Si querés forzar una actualización hoy mismo:
            </p>
            <ol>
              <li>Entrá a <strong>GitHub Actions</strong> con el botón de abajo.</li>
              <li>Tocá <strong>Actualizar eventos y publicar web app</strong>.</li>
              <li>Tocá el botón <strong>Run workflow</strong> (verde) y esperá ~1 minuto.</li>
              <li>Volvé acá y tocá <strong>⟳ Recargar datos ahora</strong>.</li>
            </ol>
            <div style="margin-top:4px">
              <a class="btn-secondary" href="https://github.com/seandrius/eventjach/actions" target="_blank" rel="noopener noreferrer">
                Abrir GitHub Actions ↗
              </a>
            </div>
          </div>

          <div class="help-card">
            <h3>💻 En tu PC (Local · 16/16 fuentes)</h3>
            <p style="margin:0;color:var(--muted)">
              Desde tu PC en Argentina también toma MNBA y Palacio Libertad (bloqueados desde servidores de EE.UU.):
            </p>
            <ol>
              <li>Abrí la carpeta <code>v3/</code> en Windows.</li>
              <li>Hacé doble clic en <code>actualizar.bat</code> (tarda ~5–10 s).</li>
              <li>Volvé a esta pestaña y tocá <strong>⟳ Recargar datos ahora</strong> (o <code>Ctrl + F5</code>).</li>
            </ol>
            <p style="margin:4px 0 0;font-size:11.5px;color:var(--muted)">
              Para abrir la app en PC usá siempre <code>iniciar.bat</code>.
            </p>
          </div>
        </div>
      </div>
      <div class="dlg-foot">
        <button type="button" class="btn-secondary" id="btn-reload-help">⟳ Recargar datos ahora</button>
        <button type="button" class="btn-primary" data-close-dlg="help-dialog">Entendido</button>
      </div>
    `;
    dlg.showModal();
  }

  // Carga de datos
  async function loadData(showFeedback = false) {
    try {
      const res = await fetch(`data/events.json?t=${Date.now()}`, { cache: "no-store" });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const data = await res.json();
      state.meta = {
        generated_at: data.generated_at || "",
        sources: data.sources || [],
        stats: data.stats || {},
      };
      if (data.taxonomy) state.taxonomy = data.taxonomy;
      state.events = (data.events || []).map((e) => ({
        ...e,
        _start: parseDate(e.start_date),
        _end: parseDate(e.end_date || e.start_date),
      }));
      render();
      if (showFeedback) showToast(`Datos recargados (${state.events.length} eventos)`);
    } catch (err) {
      $("#view-output").innerHTML = `
        <div class="empty-box">
          <h2 style="margin:0 0 8px">No se pudo cargar data/events.json</h2>
          <p style="margin:0;font-size:13px;color:var(--muted)">
            Si abriste <code>index.html</code> directo con doble clic, el navegador bloquea la lectura local de JSON.
            Ejecutá <strong><code>v3/iniciar.bat</code></strong> para abrir la app en <code>http://localhost:8080</code>.
          </p>
        </div>
      `;
    }
  }

  function resetFilters() {
    state.period = "all";
    state.zone = "all";
    state.access = "all";
    state.category = "all";
    state.subcategory = "all";
    state.search = "";
    $("#filter-period").value = "all";
    $("#filter-zone").value = "all";
    $("#filter-access").value = "all";
    $("#search-input").value = "";
    render();
  }

  // Listeners globales
  function bindEvents() {
    $("#btn-theme").addEventListener("click", toggleTheme);
    $("#btn-help").addEventListener("click", openHelpDialog);
    $("#btn-sources").addEventListener("click", openSourcesDialog);
    $("#kpi-mine").addEventListener("click", openMineDialog);

    $("#kpi-weekend").addEventListener("click", () => {
      state.period = "weekend";
      state.zone = "all";
      state.view = "cards";
      $("#filter-period").value = "weekend";
      $("#filter-zone").value = "all";
      render();
    });

    $("#kpi-upcoming").addEventListener("click", () => {
      state.access = "proxima";
      state.view = "radar";
      $("#filter-access").value = "proxima";
      render();
    });

    $("#kpi-new").addEventListener("click", () => {
      state.access = "new";
      state.view = "cards";
      $("#filter-access").value = "new";
      render();
    });

    $("#search-input").addEventListener("input", (e) => {
      state.search = e.target.value;
      render();
    });
    $("#btn-clear-search").addEventListener("click", () => {
      state.search = "";
      $("#search-input").value = "";
      render();
    });
    $("#filter-period").addEventListener("change", (e) => {
      state.period = e.target.value;
      render();
    });
    $("#filter-zone").addEventListener("change", (e) => {
      state.zone = e.target.value;
      render();
    });
    $("#filter-access").addEventListener("change", (e) => {
      state.access = e.target.value;
      render();
    });
    $("#sort-by").addEventListener("change", (e) => {
      state.sort = e.target.value;
      render();
    });
    $("#btn-reset").addEventListener("click", resetFilters);

    // Light dismiss en todos los <dialog>
    document.querySelectorAll("dialog.modal").forEach((dlg) => {
      dlg.addEventListener("click", (e) => {
        if (e.target === dlg) dlg.close();
      });
    });

    // Guardado automático de notas en el modal
    document.addEventListener("input", (e) => {
      if (e.target.id === "dlg-note-input") {
        const id = e.target.dataset.noteId;
        const val = e.target.value.trim();
        if (val) state.user.notes[id] = val;
        else delete state.user.notes[id];
        saveUserState();
        render();
      }
    });

    // Delegación de clics
    document.addEventListener("click", async (e) => {
      const t = e.target;

      if (t.id === "btn-empty-reset") return resetFilters();
      if (t.id === "btn-reload-json") {
        $("#sources-dialog").close();
        return loadData(true);
      }
      if (t.id === "btn-reload-help") {
        $("#help-dialog").close();
        return loadData(true);
      }
      if (t.id === "btn-unhide-all") {
        state.user.hidden.clear();
        saveUserState();
        $("#mine-dialog").close();
        render();
        return showToast("Eventos ocultos restaurados");
      }
      if (t.id === "btn-copy-mine-txt") {
        const list = state.events.filter((x) => state.user.going.has(x.id) || state.user.interested.has(x.id));
        if (!list.length) return showToast("No tenés eventos en Mi Agenda");
        const lines = list.map((x) => {
          const mark = state.user.going.has(x.id) ? "🎟 VOY" : "★ INTERESA";
          return `${mark} · ${x.title} — ${x.date_label} | ${x.venue} | ${x.url}`;
        });
        await navigator.clipboard.writeText(lines.join("\n"));
        return showToast("Lista copiada al portapapeles");
      }
      if (t.id === "btn-copy-backup") {
        const txt = $("#mine-import-box").value;
        await navigator.clipboard.writeText(txt);
        return showToast("Código de respaldo copiado");
      }
      if (t.id === "btn-import-backup") {
        try {
          const parsed = JSON.parse($("#mine-import-box").value);
          state.user.interested = new Set(parsed.interested || []);
          state.user.going = new Set(parsed.going || []);
          state.user.hidden = new Set(parsed.hidden || []);
          state.user.notes = parsed.notes || {};
          saveUserState();
          render();
          openMineDialog();
          return showToast("Respaldo aplicado correctamente");
        } catch (_) {
          return showToast("JSON de respaldo inválido");
        }
      }

      const closeBtn = t.closest("[data-close-dlg]");
      if (closeBtn) return document.getElementById(closeBtn.dataset.closeDlg)?.close();

      const viewBtn = t.closest("[data-view]");
      if (viewBtn) {
        state.view = viewBtn.dataset.view;
        return render();
      }

      const catBtn = t.closest("[data-cat]");
      if (catBtn) {
        state.category = catBtn.dataset.cat;
        state.subcategory = "all";
        return render();
      }

      const subBtn = t.closest("[data-sub]");
      if (subBtn) {
        state.subcategory = subBtn.dataset.sub;
        return render();
      }

      const openBtn = t.closest("[data-open]");
      if (openBtn) return openEventDialog(openBtn.dataset.open);

      const openFromDay = t.closest("[data-open-from-day]");
      if (openFromDay) {
        $("#day-dialog").close();
        return openEventDialog(openFromDay.dataset.openFromDay);
      }

      const openFromMine = t.closest("[data-open-from-mine]");
      if (openFromMine) {
        $("#mine-dialog").close();
        return openEventDialog(openFromMine.dataset.openFromMine);
      }

      const dayBtn = t.closest("[data-day]");
      if (dayBtn) return openDayDialog(dayBtn.dataset.day);

      const calStep = t.closest("[data-cal-step]");
      if (calStep) {
        state.calMonth = new Date(
          state.calMonth.getFullYear(),
          state.calMonth.getMonth() + Number(calStep.dataset.calStep),
          1
        );
        return render();
      }
      if (t.closest("[data-cal-today]")) {
        state.calMonth = new Date(TODAY.getFullYear(), TODAY.getMonth(), 1);
        return render();
      }

      const tlSpan = t.closest("[data-tl-span]");
      if (tlSpan) {
        state.tlSpan = Number(tlSpan.dataset.tlSpan);
        return render();
      }
      if (t.closest("[data-tl-group]")) {
        state.tlGroupByCat = !state.tlGroupByCat;
        return render();
      }

      const mapFocus = t.closest("[data-map-focus]");
      if (mapFocus && state.leafletMap) {
        const mode = mapFocus.dataset.mapFocus;
        if (mode === "caballito") state.leafletMap.setView([CABALLITO.lat, CABALLITO.lng], 13);
        else if (mode === "amba") state.leafletMap.setView([-34.5, -58.53], 11);
        else state.leafletMap.setView([-37.5, -65.0], 5);
        return;
      }

      const mapPan = t.closest("[data-map-pan]");
      if (mapPan) {
        const ev = state.events.find((x) => x.id === mapPan.dataset.mapPan);
        if (ev && state.leafletMap) {
          state.leafletMap.setView([ev.lat, ev.lng], ev.zone === "Interior" ? 9 : 15);
          const key = `${ev.lat.toFixed(4)},${ev.lng.toFixed(4)}`;
          const mk = state.leafletMarkers?.get(key);
          if (mk) mk.openPopup();
        }
        return;
      }

      const starBtn = t.closest("[data-star],[data-dlg-star]");
      if (starBtn) {
        const id = starBtn.dataset.star || starBtn.dataset.dlgStar;
        if (state.user.interested.has(id)) {
          state.user.interested.delete(id);
          showToast("Quitado de Me interesa");
        } else {
          state.user.interested.add(id);
          showToast("Guardado en Me interesa");
        }
        saveUserState();
        render();
        if (starBtn.dataset.dlgStar) openEventDialog(id);
        return;
      }

      const goingBtn = t.closest("[data-going],[data-dlg-going]");
      if (goingBtn) {
        const id = goingBtn.dataset.going || goingBtn.dataset.dlgGoing;
        if (state.user.going.has(id)) {
          state.user.going.delete(id);
          showToast("Quitado de Voy");
        } else {
          state.user.going.add(id);
          state.user.interested.add(id);
          showToast("Marcado como Confirmado (Voy)");
        }
        saveUserState();
        render();
        if (goingBtn.dataset.dlgGoing) openEventDialog(id);
        return;
      }

      const hideBtn = t.closest("[data-hide]");
      if (hideBtn) {
        const id = hideBtn.dataset.hide;
        if (state.user.hidden.has(id)) {
          state.user.hidden.delete(id);
          showToast("Evento restaurado");
        } else {
          state.user.hidden.add(id);
          showToast("Evento ocultado (reversible desde el filtro)");
        }
        saveUserState();
        return render();
      }

      const icsBtn = t.closest("[data-ics]");
      if (icsBtn) {
        const ev = state.events.find((x) => x.id === icsBtn.dataset.ics);
        if (ev) downloadICS(ev);
      }
    });
  }

  // Inicio
  initTheme();
  bindEvents();
  loadData(false);

  if ("serviceWorker" in navigator && location.protocol.startsWith("http")) {
    navigator.serviceWorker.register("sw.js").catch(() => {});
  }
})();
