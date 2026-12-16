// The "Salute" page (D2-142) and its charts (D2-139). Loaded after app.js:
// it uses h, svg, api, dateIt, toast, cards and the card drawers from there.
//
// Her 15–16 Dec: every Oggi card opens its section here; what she saves on a
// card is drawn in the charts at once. Each day is coloured by its cycle phase
// (the phase name is always written too: colour is never the only sign).
// A day with nothing saved is an empty slot, never an invented 0.

// Categorical colours of the phases, checked with the dataviz validator on the
// pink surface (CVD and normal-vision separation pass; contrast is low for three,
// so the names are always written next to them and the table repeats every value).
const PHASE_COLORS = { mestruale: "#ec4647", follicolare: "#00b894", ovulatoria: "#f2a600", luteale: "#6a4ce2", "in arrivo": "#ee7fac" };
const NO_PHASE = "#b9a3ad";
const phaseColor = (phase) => PHASE_COLORS[phase] || NO_PHASE;

// The sections that show the same live card as Oggi (the same data and buttons).
const LIVE_CARDS = { ciclo: "cycle", sonno: "sleep", integratori: "supplements", lettura: "books" };
const health = { period: "week", start: null, end: null, series: null, failed: null };
const one = (n) => String(Math.round(n * 10) / 10).replace(".", ",");

async function loadHealth(part) {
  const { sections } = await api("/api/health");
  $("#health-sections").replaceChildren(...sections.map((section) => h("article",
    { class: "glass deep " + (section.key === "energia" ? "span12" : "span6") + (LIVE_CARDS[section.key] && section.key !== "ciclo" ? " tile" : ""), id: "salute-" + section.key },
    h("h2", {}, section.title),
    ...(LIVE_CARDS[section.key] ? [h("div", { "data-card": LIVE_CARDS[section.key], class: "live" })]
      : CHARTS[section.key] ? [] : [h("p", { class: "placeholder" }, section.placeholder)]),  // never an invented number
    ...(CHARTS[section.key] ? [h("div", { class: "chart-box", id: "chart-" + section.key })] : []))));
  if (state) renderHome();  // fills the cycle box
  renderSupplements();
  renderSleep();
  renderBooks();
  drawLegend();
  const target = part && document.getElementById("salute-" + part);
  if (target) target.scrollIntoView({ block: "start" });
  await loadSeries();
}

async function loadSeries() {
  const query = new URLSearchParams({ period: health.period });
  if (health.period === "custom") {
    if (!health.start || !health.end) return;  // waits for both dates
    query.set("start", health.start); query.set("end", health.end);
  }
  try { health.series = await api("/api/health/series?" + query); health.failed = null; }
  catch (failure) { health.series = null; health.failed = failure.message; }
  drawCharts();
}

// --- the period switch (her 15 Dec: by week, switchable to month or a chosen period) ---

function setupHealthPeriod() {
  for (const button of document.querySelectorAll("#health-period [data-period]")) {
    button.addEventListener("click", () => {
      health.period = button.dataset.period;
      for (const other of document.querySelectorAll("#health-period [data-period]")) {
        other.classList.toggle("on", other === button);
        other.setAttribute("aria-pressed", String(other === button));
      }
      $("#health-range").hidden = health.period !== "custom";
      loadSeries();
    });
  }
  for (const [id, field] of [["#health-start", "start"], ["#health-end", "end"]]) {
    $(id).addEventListener("change", (event) => { health[field] = event.target.value || null; loadSeries(); });
  }
}

function drawLegend() {
  $("#health-legend").replaceChildren(...Object.entries(PHASE_COLORS).map(([phase, color]) =>
    h("span", { class: "key" }, h("i", { style: `background:${color}` }), phase)),
    h("span", { class: "key" }, h("i", { style: `background:${NO_PHASE}` }), "fase non nota"));
}

// --- the charts ------------------------------------------------------------------

const CHARTS = {
  sonno: (series) => [
    stat(series.summary.sleep_avg == null ? "—" : one(series.summary.sleep_avg) + " h",
      `media di ${series.summary.sleep_nights} notti salvate su ${series.summary.days_elapsed}`),
    bars(series.days, "sleep", 12, (d) => `${one(d.sleep)} ore`)],
  energia: (series) => [
    stat(series.summary.energy_avg == null ? "—" : one(series.summary.energy_avg) + " / 5",
      "media dalla risposta della sera su Telegram"),
    timeline(series),
    energyLine(series.days),
    byPhase(series.summary.energy_by_phase)],
  integratori: (series) => {
    const list = series.summary.supplements;
    if (!list.length) return [h("p", { class: "placeholder" }, "Aggiungi un integratore per vedere il grafico.")];
    return [
      stat(`${series.summary.supplements_all_days} / ${series.summary.days_elapsed}`, "giorni con tutti gli integratori presi"),
      h("div", { class: "pills" }, ...list.map((s) => h("span", { class: "pill" }, `${s.name}: ${s.days} giorni`))),
      series.days.some((d) => d.supplements) ? bars(series.days, "supplements", list.length, (d) => `${d.supplements} di ${list.length} presi`)
        : h("p", { class: "placeholder" }, "Nessun integratore segnato in questo periodo."),
      h("p", { class: "sub" }, "L'orario in cui li prendi non è ancora salvato: qui vedi solo se li hai presi.")];
  },
  // Without cycle settings the live card above already says where to set them.
  ciclo: (series) => series.phases.length ? [h("p", { class: "sub" }, "Le fasi del periodo scelto"), timeline(series)] : [],
  lettura: (series) => [
    stat(String(series.summary.pages_total), "pagine lette nel periodo"),
    bars(series.days, "pages", Math.max(10, ...series.days.map((d) => d.pages || 0)), (d) => `${d.pages} pagine`)],
};

function drawCharts() {
  for (const [key, draw] of Object.entries(CHARTS)) {
    const box = document.getElementById("chart-" + key);
    if (!box) continue;
    if (health.failed) { box.replaceChildren(note(`Grafico non disponibile: ${health.failed}`, "bad")); continue; }
    if (!health.series) { box.replaceChildren(h("p", { class: "muted" }, "…")); continue; }
    box.replaceChildren(...draw(health.series));
  }
  drawTable();
}

// The energy line is drawn at the box's width: drawn again when the window changes size.
let resized = null;
window.addEventListener("resize", () => {
  clearTimeout(resized);
  resized = setTimeout(() => { if (health.series && !$("#page-salute").hidden) drawCharts(); }, 200);
});

function stat(big, text) {
  return h("div", { class: "stat" }, h("div", { class: "big" }, big), h("div", { class: "split" }, text));
}

function tip(d, text) {
  return `${dateIt(d.day)}: ${text}` + (d.phase ? ` · fase ${d.phase}` : "");
}

function bars(days, field, top, describe) {
  // One bar a day, coloured by the day's phase; an empty slot where nothing was saved.
  const saved = days.filter((d) => d[field] != null);
  const chart = h("div", { class: "usage-chart health-chart" }, ...days.map((d, n) => {
    const edge = n < days.length / 4 ? " start" : n > (days.length * 3) / 4 ? " end" : "";
    const value = d[field];
    if (value == null) return h("div", { class: "bar empty" + (d.future ? " future" : "") });
    const bar = h("div", { class: "bar" + edge, tabindex: "0",
      style: `height:${value ? Math.max(3, Math.min(100, (value / top) * 100)) : 0}%;background:${phaseColor(d.phase)}` },
      h("span", { class: "tip" }, tip(d, describe(d))));
    bar.setAttribute("aria-label", tip(d, describe(d)));
    return bar;
  }));
  return h("div", {}, saved.length ? chart : h("p", { class: "placeholder" }, "Ancora nessun valore salvato in questo periodo."),
    ...(saved.length ? [axis(days)] : []));
}

function axis(days) {
  return h("div", { class: "usage-axis" }, h("span", {}, dateIt(days[0].day)), h("span", {}, dateIt(days[days.length - 1].day)));
}

function timeline(series) {
  // Her 15 Dec: the cycle phases written above the energy line, as a timeline.
  if (!series.phases.length) return h("p", { class: "placeholder" }, "Imposta la data del ciclo in Impostazioni per vedere le fasi.");
  const total = series.days.length;
  const dayIndex = Object.fromEntries(series.days.map((d, n) => [d.day, n]));
  const parts = [];
  let at = 0;
  for (const run of series.phases) {
    const from = dayIndex[run.start], to = dayIndex[run.end];
    if (from > at) parts.push(h("div", { class: "seg", style: `flex:${from - at}` }));
    const width = to - from + 1;
    parts.push(h("div", { class: "seg", style: `flex:${width}`, title: `${run.phase}: ${dateIt(run.start)} – ${dateIt(run.end)}` },
      h("i", { style: `background:${phaseColor(run.phase)}` }), h("span", {}, width / total > 0.1 ? run.phase : "")));
    at = to + 1;
  }
  if (at < total) parts.push(h("div", { class: "seg", style: `flex:${total - at}` }));
  return h("div", { class: "timeline" }, ...parts);
}

function energyLine(days) {
  // Her 15 Dec: a line of her energy over time; a gap where no answer was saved.
  if (!days.some((d) => d.energy != null)) return h("p", { class: "placeholder" }, "Ancora nessuna energia salvata in questo periodo.");
  // Drawn at the box's real width, so the dots stay round (no stretched viewBox).
  const box = document.getElementById("chart-energia");
  const W = Math.max(240, (box && box.clientWidth ? box.clientWidth : 600) - 18), H = 150, pad = 12, step = days.length > 1 ? (W - 2 * pad) / (days.length - 1) : 0;
  const x = (n) => pad + n * step, y = (v) => H - pad - ((v - 1) / 4) * (H - 2 * pad);
  let path = "", open = false;
  days.forEach((d, n) => {
    if (d.energy == null) { open = false; return; }
    path += `${open ? "L" : "M"}${x(n).toFixed(1)},${y(d.energy).toFixed(1)}`;
    open = true;
  });
  const grid = [1, 3, 5].map((v) => svg("line", { x1: 0, x2: W, y1: y(v), y2: y(v), class: "grid-line" }));
  const marks = days.flatMap((d, n) => d.energy == null ? [] : [
    svg("circle", { cx: x(n), cy: y(d.energy), r: 5, fill: phaseColor(d.phase), class: "dot-mark" }),
    svg("circle", { cx: x(n), cy: y(d.energy), r: 14, class: "hit", tabindex: "0" },
      svg("title", {}, tip(d, `energia ${d.energy}/5`)))]);
  return h("div", { class: "energy" },
    h("div", { class: "energy-y" }, h("span", {}, "5"), h("span", {}, "3"), h("span", {}, "1")),
    svg("svg", { viewBox: `0 0 ${W} ${H}`, class: "energy-svg", role: "img",
      "aria-label": "La tua energia giorno per giorno, da 1 a 5" },
      ...grid, svg("path", { d: path, class: "energy-path" }), ...marks),
    axis(days));
}

function byPhase(averages) {
  const rows = Object.entries(averages);
  if (!rows.length) return h("span");
  return h("div", { class: "pills" }, ...rows.map(([phase, avg]) =>
    h("span", { class: "pill" }, h("i", { class: "swatch", style: `background:${phaseColor(phase)}` }), `${phase}: ${one(avg)}`)));
}

function drawTable() {
  // The table view of every chart: the same values, in words.
  const box = $("#health-table");
  if (!health.series) { box.replaceChildren(); return; }
  const dash = (v) => (v == null ? "—" : one(v));
  const rows = health.series.days.filter((d) => !d.future);
  box.replaceChildren(h("details", {}, h("summary", {}, "Tabella dei giorni"),
    usageTable(["Giorno", "Fase", "Sonno (h)", "Energia", "Pagine", "Integratori"],
      rows.map((d) => [dateIt(d.day), d.phase || "—", dash(d.sleep), dash(d.energy), dash(d.pages), dash(d.supplements)]))));
}
