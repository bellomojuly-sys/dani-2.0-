// Dani dashboard: one page that asks the server for the state every few
// seconds and redraws. No framework. Every text from outside is put in the
// page with textContent (through h()), never as HTML.

const POLL_MS = 5000;        // how often the page asks the server
const UNDO_MS = 5000;        // the "Annulla" seconds before a tick is written
const WEEKDAYS = ["dom", "lun", "mar", "mer", "gio", "ven", "sab"];
const MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"];

let state = null;            // the last answer of /api/state
const SAVED_STATE = "dani-state";  // the last answer, kept on her device so the next open draws at once
const pending = new Map();   // id -> timer: ticked, still inside the undo seconds
const sent = new Set();      // ids already written, hidden until the server drops them

const $ = (selector) => document.querySelector(selector);

function h(tag, attrs = {}, ...kids) {
  const node = document.createElement(tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (name === "class") node.className = value;
    else if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else if (name === "style") node.style.cssText = value;
    else if (value !== false && value != null) node.setAttribute(name, value);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) node.append(kid);
  return node;
}

// --- talking to the server ---------------------------------------------------

async function api(path, options = {}) {
  const headers = { ...(options.headers || {}) };
  const pin = localStorage.getItem("dani-pin");
  if (pin) headers["X-Dani-Pin"] = pin;
  if (options.json !== undefined) {
    headers["Content-Type"] = "application/json";
    options = { ...options, body: JSON.stringify(options.json) };
  }
  const response = await fetch(path, { ...options, headers });
  if (response.status === 401) {
    const typed = prompt("PIN di Dani");
    if (typed) { localStorage.setItem("dani-pin", typed); return api(path, options); }
  }
  if (!response.ok) {
    let detail = `errore ${response.status}`;
    try { const body = await response.json(); if (typeof body.detail === "string") detail = body.detail; } catch (_) {}
    throw new Error(detail);
  }
  return response.json();
}

let polling = false;         // one /api/state at a time: a waking server must not pile them up
async function poll() {
  if (polling) return;
  polling = true;
  try {
    state = await api("/api/state");
    try { localStorage.setItem(SAVED_STATE, JSON.stringify(state)); } catch (_) { /* full or private mode: next open just waits */ }
    for (const id of [...sent]) if (!isListed(id)) sent.delete(id);
    render();
  } catch (failure) {
    $("#fresh").className = "fresh bad";
    $("#fresh").textContent = (state ? `dati delle ${state.now.slice(11, 16)} · ` : "") + `server non raggiungibile (${failure.message})`;
  } finally {
    polling = false;
  }
}

function isListed(id) {
  return state.tasks.some((t) => t.id === id) || state.events.some((e) => e.key === id);
}
const gone = (id) => pending.has(id) || sent.has(id);

// --- small helpers -----------------------------------------------------------

const clock = (iso) => iso.slice(11, 16);
const dayOf = (iso) => iso.slice(0, 10);
const minutes = (iso) => Number(iso.slice(11, 13)) * 60 + Number(iso.slice(14, 16));
function dateIt(day) {
  const date = new Date(day + "T12:00:00");
  return `${WEEKDAYS[date.getDay()]} ${date.getDate()} ${MONTHS[date.getMonth()]}`;
}
function calendarClass(name) {
  const key = (name || "").toLowerCase();
  if (key.includes("studio")) return "c-studio";
  if (key.includes("univ")) return "c-uni";
  if (key.includes("lavoro")) return "c-lavoro";
  return "";
}
function areaClass(area) {
  const key = (area || "").toLowerCase();
  if (key.includes("univ")) return "c-uni";
  if (key.includes("carriera") || key.includes("ict")) return "c-lavoro";
  return "";
}

function toast(text, { action, onAction, bad = false, ms = 4000 } = {}) {
  const node = h("div", { class: "toast" + (bad ? " bad" : "") }, h("span", {}, text));
  if (action) node.append(h("button", { onclick: () => { onAction(); node.remove(); } }, action));
  $("#toasts").append(node);
  setTimeout(() => node.remove(), ms);
  return node;
}

// --- ticking -----------------------------------------------------------------

function tick(kind, id, title) {
  if (gone(id)) return;
  const timer = setTimeout(async () => {
    pending.delete(id);
    sent.add(id);
    try {
      const done = await api("/api/tick", { method: "POST", json: { kind, id } });
      if (done.ask_time) askTime(done.ask_time);  // D2-121
      poll();
    } catch (failure) {
      sent.delete(id);
      toast(`Non scritto: ${title} — ${failure.message}`, { bad: true, ms: 8000 });
      render();
    }
  }, UNDO_MS);
  pending.set(id, timer);
  const what = kind === "task" ? "Notion → Done"
    : (state.calendar_write && state.calendar_write.delete ? "cancellato da Google Calendar" : "nascosto, da cancellare dal calendario");
  toast(`Fatto: ${title} (${what})`, {
    action: "Annulla", ms: UNDO_MS,
    onAction: () => { clearTimeout(timer); pending.delete(id); render(); },
  });
  render();
}

// --- "quanto ci hai messo?" (D2-121) ------------------------------------------
// After a task is Done, Dani asks how long it really took and saves it in
// Notion "Actual Time": the estimates learn from it (D2-122). Quick answers or
// her own words ("1h30", "mezz'ora"); the server reads them, nothing is guessed.

const TIME_CHOICES = [["30 min", "30 min"], ["1 h", "1 ora"], ["2 h", "2 ore"], ["3 h", "3 ore"], ["4 h", "4 ore"]];

function askTime(tasks) {
  for (const task of tasks) {
    const input = h("input", { class: "time-input", placeholder: "es. 1h30", "aria-label": "Quanto ci hai messo" });
    const card = h("div", { class: "toast time-ask" });
    const send = async (text) => {
      if (!text.trim()) return;
      try {
        const saved = await api("/api/actual-time", { method: "POST", json: { task_id: task.id, text } });
        card.remove();
        toast(saved.message);
      } catch (failure) {
        toast(`Non segnato: ${failure.message}`, { bad: true, ms: 6000 });
      }
    };
    input.addEventListener("keydown", (event) => { if (event.key === "Enter") send(input.value); });
    card.append(
      h("span", {}, `Quanto ci hai messo per «${task.title}»?`),
      h("div", { class: "time-choices" },
        ...TIME_CHOICES.map(([label, text]) => h("button", { onclick: () => send(text) }, label)),
        input, h("button", { onclick: () => send(input.value) }, "Salva"),
        h("button", { class: "time-skip", "aria-label": "Non adesso", onclick: () => card.remove() }, "✕")),
    );
    $("#toasts").append(card);
  }
}

function tickButton(kind, id, title) {
  // stopPropagation: the element around the button opens the chat on click.
  return h("button", { class: "tick", "aria-label": `Segna come fatto: ${title}`, title: "Fatto",
    onclick: (event) => { event.stopPropagation(); tick(kind, id, title); } }, "✓");
}

// --- asking Dani about one event or block ------------------------------------

// Clicking an event or a planner block opens the chat with its reference
// already written, so she only adds what she wants ("riprogrammalo",
// "questo blocco mi serve libero"). Nothing is sent and nothing is written:
// a move still goes model → proposal → her Conferma (propose.py).

function whenPhrase(item) {
  return item.all_day ? dateIt(dayOf(item.start)) : `${dateIt(dayOf(item.start))} ${clock(item.start)}–${clock(item.end)}`;
}

function prefillChat(text) {
  openChat();
  const input = $("#chat-input");
  input.value = text;
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
}

function askAboutEvent(event) {
  // The chat numbers the events exactly as /api/state lists them (e1, e2, …).
  const index = state.events.findIndex((e) => e.key === event.key);
  const ref = index >= 0 ? `${"e" + (index + 1)} ` : "";
  prefillChat(`Sull'evento ${ref}«${event.title}» (${whenPhrase(event)}): `);
}

function askAboutBlock(block) {
  prefillChat(`Sul blocco di studio «${block.title}» (${whenPhrase(block)}): `);
}

// --- accepting and rejecting planner blocks (D2-052) -------------------------

// Accept asks the server for a preview (nothing is written) and shows it in
// the chat with Conferma / Rifiuta. Reject hides the block and tells the
// planner not to propose it again, with 5 s of Annulla.

async function acceptBlock(block) {
  openChat();
  if (!state.calendar_write.create_block) {
    addMessage("note", "Il calendario studio non è collegato in scrittura: non posso creare il blocco.");
    return;
  }
  try {
    const answer = await api("/api/block", { method: "POST", json: { task_id: block.task_id, start: block.start, end: block.end, step: block.step } });
    addMessage("assistant", answer.reply);
    addBlockProposal(answer.proposal);
  } catch (failure) {
    addMessage("note", `Non posso proporre il blocco: ${failure.message}`);
  }
}

async function rejectBlock(block) {
  try {
    await api("/api/block/reject", { method: "POST", json: { task_id: block.task_id } });
    toast(`Blocco «${block.title}» rifiutato: non lo propongo più.`, {
      action: "Annulla", ms: UNDO_MS,
      onAction: async () => { await api("/api/block/restore", { method: "POST", json: { task_id: block.task_id } }).catch(() => {}); poll(); },
    });
    poll();
  } catch (failure) {
    toast(`Non rifiutato: ${failure.message}`, { bad: true });
  }
}

function blockButtons(block) {
  const stop = (fn) => (event) => { event.stopPropagation(); fn(block); };
  return h("div", { class: "row" },
    h("button", { class: "btn small", title: "Metti questo blocco nel calendario studio", onclick: stop(acceptBlock) }, "Accetta"),
    h("button", { class: "btn ghost small", title: "Non proporre più questo blocco", onclick: stop(rejectBlock) }, "Rifiuta"));
}

const ASK_HINT = "Clicca per parlarne con Dani";

// --- Home --------------------------------------------------------------------

// --- Oggi cards (design review 15 Dec): mail summary D2-140, books D2-136, supplements D2-137 ---
// Their data comes from their own endpoints, not from /api/state: loaded when Oggi opens,
// every few minutes, and again after each of her taps.

const CARDS_MS = 5 * 60 * 1000;
const cards = { mail: null, books: null, supplements: null, sleep: null };
const failed = (reason) => ({ failed: reason.message || String(reason) });

async function loadCards() {
  const [mail, books, supplements, sleep, goal] = await Promise.allSettled(
    [api("/api/mail/summary"), api("/api/books"), api("/api/supplements"), api("/api/sleep"), api("/api/goal")]);
  cards.goal = goal.status === "fulfilled" ? goal.value.goal : null;
  cards.mail = mail.status === "fulfilled" ? mail.value : failed(mail.reason);
  cards.books = books.status === "fulfilled" ? books.value : failed(books.reason);
  cards.supplements = supplements.status === "fulfilled" ? supplements.value : failed(supplements.reason);
  cards.sleep = sleep.status === "fulfilled" ? sleep.value : failed(sleep.reason);
  renderCards();
}

function renderCards() {
  renderGoal();
  renderMail();
  renderBooks();
  renderSupplements();
  renderSleep();
}

function renderGoal() {
  // Her 15 Dec: one goal a month from "Piano 2027"; the three of the year stay small under it.
  const goal = cards.goal;
  $("#goal-card").hidden = !goal;
  if (!goal) return;
  $("#goal-month").textContent = goal.upcoming ? `da ${goal.month}` : goal.month;
  $("#home-goal").replaceChildren(h("div", { class: "phase" }, goal.goal),
    ...goal.year_goals.map((line) => h("p", { class: "sub" }, line)));
}

const note = (text, dot = "off") => h("p", { class: "muted" }, h("span", { class: "dot " + dot }), text);

function renderMail() {
  const mail = cards.mail;
  $("#mail-note").textContent = mail && mail.updated ? `riassunto · aggiornato alle ${clock(mail.updated)}` : "riassunto";
  if (!mail) { $("#home-mail").replaceChildren(h("p", { class: "muted" }, "Leggo le mail…")); return; }
  if (mail.failed || mail.error) {
    const text = mail.failed || mail.error;  // not set up yet is grey, a real failure is red
    $("#home-mail").replaceChildren(note(text, /non è collegato/.test(text) ? "off" : "bad"));
    return;
  }
  // Her 15 Dec: "voglio solo il riassunto", grouped; newsletters and ads are already left out by the server.
  $("#home-mail").replaceChildren(...(mail.groups.length ? mail.groups.map((group) => h("div", { class: "group" },
    h("b", {}, group.name), ...group.lines.map((line) => h("p", {}, line))))
    : [h("p", { class: "muted" }, "Niente di nuovo da persone o ordini.")]));
}

function renderBooks() {
  // Her 16 Dec: the reading card opens Salute like the others; there it also shows the archive.
  for (const box of cardBoxes("books")) drawBooks(box, !!box.closest("#page-salute"));
}

function drawBooks(box, withArchive) {
  const books = cards.books;
  if (!books) { box.replaceChildren(h("p", { class: "muted" }, "…")); return; }
  if (books.failed) { box.replaceChildren(note(books.failed, "bad")); return; }
  if (!books.enabled) { box.replaceChildren(note("Il diario dei libri non è collegato (NOTION_BOOKS_DB_ID).")); return; }
  const kids = [];
  const book = books.book;
  if (book) {
    const share = book.total_pages ? Math.min(100, Math.round(100 * book.current_page / book.total_pages)) : 0;
    kids.push(h("div", { class: "big" }, String(book.current_page), h("small", {}, `/ ${book.total_pages} pagine`)),
      h("div", { class: "meter" }, h("i", { style: `width:${share}%` })),
      h("p", { class: "sub" }, book.title + (book.author ? ` · ${book.author}` : "")
        + (book.expected_end ? ` · lo finisci il ${dateIt(book.expected_end)}` : "")),
      // Her 15 Dec: a short summary of the book she is reading (1–3 sentences from the server, may be empty).
      ...(book.summary ? [h("p", { class: "summary" }, book.summary)] : []),
      h("div", { class: "pills" }, ...[10, 25].map((n) => h("button", { class: "pill", onclick: stopThen(() => addPages(n)) }, `+${n}`)),
        h("span", { class: "sub", style: "align-self:center" }, books.pages_today ? `oggi ${books.pages_today} pagine` : "")));
  } else {
    kids.push(h("p", { class: "muted" }, books.message || "Nessun libro in lettura."),
      h("div", { class: "pills" }, h("button", { class: "pill add", onclick: stopThen(newBook) }, "+ Nuovo libro")));
  }
  if (books.notion_error) kids.push(note(books.notion_error, "bad"));
  if (withArchive) {
    // Her 15 Dec: the archive of her books.
    kids.push(h("div", { class: "list" }, ...(books.archive.length ? books.archive.map((row) => h("div", { class: "item" },
      h("div", { class: "body" }, h("div", { class: "title" }, row.title + (row.author ? ` · ${row.author}` : "")),
        h("div", { class: "meta" }, `${row.status} · ${row.current_page}/${row.total_pages}` + (row.end ? ` · finito il ${dateIt(row.end)}` : "")))))
      : [h("div", { class: "empty" }, "L'archivio è vuoto.")])));
  }
  box.replaceChildren(...kids);
}

const stopThen = (action) => (event) => { event.stopPropagation(); action(); };

async function addPages(n) {
  // The server keeps today's total: sending the new total moves only the difference (D2-136).
  try {
    const saved = await api("/api/books/pages", { method: "PUT", json: { pages: (cards.books.pages_today || 0) + n } });
    toast(saved.finished ? "Libro finito. Brava!" : saved.notion_error || `Oggi ${saved.pages_today} pagine.`, { bad: !!saved.notion_error });
    afterSave("lettura");
  } catch (failure) { toast(`Pagine non salvate: ${failure.message}`, { bad: true }); loadCards(); }
}

async function newBook() {
  const title = prompt("Titolo del libro");
  if (!title) return;
  const pages = Number(prompt("Quante pagine ha?"));
  if (!Number.isInteger(pages) || pages <= 0) { toast("Serve il numero di pagine.", { bad: true }); return; }
  try { await api("/api/books", { method: "POST", json: { title, total_pages: pages } }); toast("Libro iniziato."); }
  catch (failure) { toast(`Non salvato: ${failure.message}`, { bad: true }); }
  loadCards();
}

function icon(name) {
  // ICONS (icons.js) holds fixed Lucide shapes, never text from outside; an unknown name is drawn as a pill.
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 24 24", fill: "none", stroke: "currentColor", "stroke-width": "2",
    "stroke-linecap": "round", "stroke-linejoin": "round", "aria-hidden": "true" })) svg.setAttribute(k, v);
  svg.innerHTML = ICONS[name] || ICONS.pill;
  return svg;
}

// Her 15 Dec: the Salute page shows the same cards as Oggi, so each card is drawn in every box marked with it.
const cardBoxes = (name) => document.querySelectorAll(`[data-card="${name}"]`);

function renderSupplements() {
  for (const box of cardBoxes("supplements")) drawSupplements(box);
}

function drawSupplements(box) {
  const data = cards.supplements;
  if (!data) { box.replaceChildren(h("p", { class: "muted" }, "…")); return; }
  if (data.failed) { box.replaceChildren(note(data.failed, "bad")); return; }
  const taken = data.supplements.filter((s) => s.taken).length;
  // replaceChildren (not h) prints a null as text, so the count is added only when there is something to count.
  box.replaceChildren(
    ...(data.supplements.length ? [h("div", { class: "big" }, String(taken), h("small", {}, `/ ${data.supplements.length} presi oggi`))]
      : [h("p", { class: "muted" }, "Aggiungi i tuoi integratori: li spunti qui ogni giorno.")]),
    h("div", { class: "pills" },
      ...data.supplements.map((s) => h("button", { class: "pill" + (s.taken ? " on" : ""), "aria-pressed": String(s.taken),
        title: s.time ? `alle ${s.time}` : "", onclick: stopThen(() => tickSupplement(s)) }, icon(s.icon), s.name)),
      h("button", { class: "pill add", onclick: stopThen(addSupplement) }, "+ Aggiungi")));
}

async function tickSupplement(supplement) {
  try {
    await api(`/api/supplements/${encodeURIComponent(supplement.name)}/tick`, { method: "PUT", json: { taken: !supplement.taken } });
    toast(supplement.taken ? `${supplement.name}: tolto.` : `${supplement.name}: preso oggi.`);
    afterSave("integratori");
  } catch (failure) { toast(`Non segnato: ${failure.message}`, { bad: true }); loadCards(); }
}

async function addSupplement() {
  const name = prompt("Nome dell'integratore");
  if (!name) return;
  try { await api("/api/supplements", { method: "POST", json: { name } }); }
  catch (failure) { toast(`Non aggiunto: ${failure.message}`, { bad: true }); }
  loadCards();
}

function renderSleep() {
  for (const box of cardBoxes("sleep")) drawSleep(box);
}

function drawSleep(box) {
  // D2-134: last night's hours with a slider; saved when she lets go, a second save the same day replaces the first.
  const data = cards.sleep;
  if (!data) { box.replaceChildren(h("p", { class: "muted" }, "…")); return; }
  if (data.failed) { box.replaceChildren(note(data.failed, "bad")); return; }
  const start = data.hours ?? 7;
  const shown = h("div", { class: "big" }, hoursIt(start), h("small", {}, data.hours == null ? "h · sposta e lascia per salvare" : "h stanotte"));
  const slider = h("input", { type: "range", min: "0", max: "12", step: "0.5", value: String(start), class: "slider",
    "aria-label": "Ore dormite stanotte" });
  slider.addEventListener("input", () => { shown.firstChild.textContent = hoursIt(Number(slider.value)); });
  slider.addEventListener("change", () => saveSleep(Number(slider.value)));
  box.replaceChildren(shown, slider, ...(data.phase ? [h("p", { class: "sub" }, `fase ${data.phase}`)] : []));
}

const hoursIt = (hours) => String(hours).replace(".", ",");

async function saveSleep(hours) {
  try {
    await api("/api/sleep", { method: "PUT", json: { hours } });
    toast(`Sonno salvato: ${hoursIt(hours)} ore.`);
    afterSave("sonno");
  } catch (failure) { toast(`Sonno non salvato: ${failure.message}`, { bad: true }); loadCards(); }
}

function afterSave(section) {
  // Her 16 Dec: a value saved on an Oggi card takes her to its section of Salute, where the chart has it;
  // saved on Salute itself, the charts are drawn again. Only after a real save: a failure stays where she is.
  loadCards().catch(() => {});
  if (location.hash.startsWith("#salute")) loadSeries();
  else location.hash = "#salute/" + section;
}

const TOP_PRIORITIES = 3;

function renderHome() {
  $("#home-date").textContent = dateIt(state.today);

  const today = state.today;
  const rows = [];
  for (const event of state.events) {
    if (dayOf(event.start) !== today || gone(event.key)) continue;
    rows.push({ sort: event.all_day ? -1 : minutes(event.start), node: h("div", { class: "item ask", title: ASK_HINT, onclick: () => askAboutEvent(event) },
      h("div", { class: "when" }, event.all_day ? "tutto il giorno" : `${clock(event.start)}–${clock(event.end)}`),
      h("div", { class: "body" }, h("div", { class: "title" }, event.title),
        h("div", { class: "meta" }, h("span", { class: "chip " + calendarClass(event.calendar) }, event.calendar))),
      event.tickable ? tickButton("event", event.key, event.title) : h("span", { class: "notick" })) });
  }
  for (const block of state.blocks) {
    if (dayOf(block.start) !== today || gone(block.task_id)) continue;
    rows.push({ sort: minutes(block.start), node: h("div", { class: "item block ask", title: ASK_HINT, onclick: () => askAboutBlock(block) },
      h("div", { class: "when" }, `${clock(block.start)}–${clock(block.end)}`),
      h("div", { class: "body" }, h("div", { class: "title" }, block.title), h("div", { class: "meta" }, "blocco proposto dal planner"), blockButtons(block)),
      tickButton("task", block.task_id, block.title)) });
  }
  rows.sort((a, b) => a.sort - b.sort);
  $("#home-events").replaceChildren(...(rows.length ? rows.map((r) => r.node) : [h("div", { class: "empty" }, "Niente in calendario oggi.")]));

  $("#priority-note").textContent = state.priority.ok ? "ordine verificato dall'AI" : `ordine per ${state.priority.reason}`;
  const reorder = $("#reorder");
  reorder.hidden = !state.chat.text;
  reorder.onclick = async () => {
    reorder.disabled = true;
    try { const r = await api("/api/priority", { method: "POST" }); toast(r.ok ? "Riordinato da Dani." : `Non riordinato: ${r.reason}`); poll(); }
    catch (failure) { toast(failure.message, { bad: true }); }
    reorder.disabled = false;
  };
  const tasks = state.tasks.filter((t) => !gone(t.id));
  // Her 15 Dec: a long ordered list is not a priority list. Oggi shows only the first 3; the rest stay in Notion.
  const shown = tasks.slice(0, TOP_PRIORITIES);
  const taskNodes = shown.map((task) => h("div", { class: "item" },
    tickButton("task", task.id, task.title),
    h("div", { class: "body" },
      h("div", { class: "title" }, task.title),
      h("div", { class: "meta" },
        task.area && h("span", { class: "chip " + areaClass(task.area) }, task.area), " ",
        [task.deadline && `scade ${dateIt(task.deadline)}`, task.priority, task.next_action && "next action"].filter(Boolean).join(" · ")),
      task.reason && h("div", { class: "meta" }, task.reason))));
  if (tasks.length > TOP_PRIORITIES) taskNodes.push(h("p", { class: "muted" }, `+ altri ${tasks.length - TOP_PRIORITIES} task aperti in Notion`));
  $("#home-tasks").replaceChildren(...(taskNodes.length ? taskNodes : [h("div", { class: "empty" }, "Nessun task aperto.")]));

  for (const box of cardBoxes("cycle")) box.replaceChildren(...cycleNodes(state.cycle));
}

function cycleNodes(cycle) {
  if (!cycle) return [h("p", { class: "muted" }, "Imposta la data del ciclo in Impostazioni per vedere la fase.")];
  const detail = cycle.day ? `giorno ${cycle.day}` : (cycle.late_days ? `${cycle.late_days} giorni di ritardo` : "atteso oggi");
  // D2-141: the phase with its dates; a late period has no end date until she says it started.
  const dates = cycle.phase_end ? `dal ${dateIt(cycle.phase_start)} al ${dateIt(cycle.phase_end)}`
    : `dal ${dateIt(cycle.phase_start)}, finché non inizia`;
  return [
    h("div", { class: "phase" }, cycle.phase, h("small", {}, detail + (cycle.estimated ? " · stima" : ""))),
    h("p", { class: "phase-dates" }, dates),
    ...(cycle.hint ? [h("p", { class: "muted", style: "margin-top:10px" }, cycle.hint)] : []),
    h("p", { class: "muted" }, `Prossimo inizio previsto: ${dateIt(cycle.next_start)}.`),
    // replaceChildren (not h) would print a false as text, so the button is added only when due.
    ...(cycle.phase === "in arrivo" ? [h("button", { class: "btn ghost small", onclick: cycleStarted }, "È iniziato oggi")] : [])];
}

// --- Settings ------------------------------------------------------------------

const SOURCE_NAMES = { notion: "Notion", calendar: "Google Calendar", gmail: "Gmail" };

function renderLifeStatus() {
  const life = state.life_context || { on: false };
  if (life.stored === "supabase") {
    // D2-151: the two pages are in Supabase and edited on this page.
    const character = state.character_context || { chars: 0 };
    $("#life-status").textContent = "Le tue due pagine sono qui sopra, salvate su Supabase.";
    $("#page-life-status").textContent = life.error ? `Dani non riesce a leggerla: ${life.error}`
      : life.chars ? `Dani la legge: ${life.chars} caratteri, entra in ogni risposta.` : "Ancora vuota: Dani non ha il tuo contesto.";
    $("#page-character-status").textContent = character.error ? `Dani non riesce a leggerla: ${character.error}`
      : character.chars ? `Dani la legge: ${character.chars} caratteri.` : "Ancora vuota: Dani usa il carattere di base.";
    return;
  }
  $("#life-status").textContent = !life.on
    ? "La pagina Notion \u201cDani \u2014 chi sono e come pianifico\u201d non \u00e8 collegata (manca NOTION_CONTEXT_PAGE_ID)."
    : life.error && !life.chars ? `La pagina Notion del contesto non si legge: ${life.error}`
    : `Il contesto principale \u00e8 la tua pagina Notion \u201cDani \u2014 chi sono e come pianifico\u201d (${life.chars} caratteri letti): correggila l\u00ec.`;
}

// --- D2-151: her two pages, in Supabase -------------------------------------------
async function loadPages() {
  let pages;
  try { pages = await api("/api/pages"); } catch (failure) { $("#own-pages").hidden = true; return; }
  $("#own-pages").hidden = false;
  $("#page-life").value = pages.life;
  $("#page-character").value = pages.character;
}

async function savePage(name) {
  const note = $(`#page-${name}-note`);
  note.textContent = "Salvo…";
  try {
    const saved = await api(`/api/pages/${name}`, { method: "PUT", json: { text: $(`#page-${name}`).value } });
    note.textContent = `Salvata su Supabase e riletta da Dani (${saved.chars} caratteri).`;
    await poll();
  } catch (failure) {
    note.textContent = "";
    toast(`Non salvata: ${failure.message}`, { bad: true, ms: 7000 });
  }
}

document.querySelectorAll("[data-page-save]").forEach((button) =>
  button.addEventListener("click", () => savePage(button.dataset.pageSave)));

function renderSources() {
  renderLifeStatus();
  $("#sources").replaceChildren(...Object.entries(SOURCE_NAMES).map(([key, name]) => {
    const source = state.sources[key];
    const dot = source.ok === true ? "" : source.ok === false ? " bad" : " off";
    const text = source.ok === true ? `ok · aggiornato alle ${clock(source.at)}:${source.at.slice(17, 19)}`
      : source.ok === false ? `errore alle ${clock(source.at)}: ${source.error}` : (source.error || "mai aggiornato");
    return h("div", { class: "item" },
      h("div", { class: "body" }, h("div", { class: "title" }, h("span", { class: "dot" + dot }), name), h("div", { class: "meta" }, text)),
      h("button", { class: "btn ghost small", disabled: key === "gmail" && !(state.mail && state.mail.on), onclick: () => refresh(key) }, "Aggiorna"));
  }));
  $("#hidden").replaceChildren(...(state.hidden_events.length ? state.hidden_events.map((entry) => h("div", { class: "item" },
    h("div", { class: "body" }, h("div", { class: "title" }, entry.title),
      h("div", { class: "meta" }, `${dateIt(dayOf(entry.start))} ${clock(entry.start)} · ${entry.calendar}`)),
    h("button", { class: "btn ghost small", onclick: async () => { await api("/api/unhide", { method: "POST", json: { key: entry.key } }); poll(); } }, "Ripristina")))
    : [h("div", { class: "empty" }, "Nessun evento nascosto.")]));
}

async function refresh(source) {
  try { state = await api("/api/refresh", { method: "POST", json: { source } }); render(); toast("Aggiornato."); }
  catch (failure) { toast(failure.message, { bad: true }); }
}

// The form is filled once (and after a save), not at every poll, so the
// polling never overwrites what is being typed.
// --- morning briefing preview (D2-061) ------------------------------------------

async function loadBriefing() {
  const note = await api("/api/briefing");
  $("#briefing-status").textContent = note.channel
    ? "Arriva sul telefono ogni mattina (ntfy). Questa è l'anteprima di oggi."
    : "Nessun canale collegato (manca NTFY_TOPIC): per ora lo vedi solo qui.";
  $("#briefing-text").textContent = `${note.title}\n\n${note.text}`;
  const button = $("#briefing-send");
  button.hidden = !note.channel;
  button.onclick = async () => {
    button.disabled = true;
    try {
      await api("/api/briefing/send?force=true", { method: "POST" });
      toast("Briefing inviato al telefono.");
    } catch (failure) { toast(`Non inviato: ${failure.message}`, { bad: true }); }
    button.disabled = false;
  };
}

async function loadSettings() {
  const settings = await api("/api/settings");
  $("#context").value = settings.context;
  if (settings.cycle) {
    $("#cycle-start").value = settings.cycle.start;
    $("#cycle-length").value = settings.cycle.cycle_length;
    $("#period-length").value = settings.cycle.period_length;
    $("#cycle-confirmed").checked = settings.cycle.confirmed;
  }
  loadHistoryNote();
  const names = [...new Set([...(state ? state.calendars : []), ...settings.tickable_calendars])].sort();
  const chosen = new Set(settings.tickable_calendars.map((n) => n.toLowerCase()));
  $("#tickable").replaceChildren(...(names.length ? names.map((name) => h("label", { class: "check" },
    h("input", { type: "checkbox", value: name, checked: chosen.has(name.toLowerCase()) ? "" : false }), name))
    : [h("div", { class: "empty" }, "Nessun calendario letto finora.")]));
}

async function loadHistoryNote() {
  // Her 16 Dec: say where the two lengths come from once the history has them.
  try {
    const { averages } = await api("/api/cycle/history");
    const parts = [averages.length != null && `ciclo ${String(averages.length).replace(".", ",")} giorni su ${averages.finished} ${averages.finished === 1 ? "ciclo completo" : "cicli completi"}`,
      averages.period_days != null && `flusso ${String(averages.period_days).replace(".", ",")} giorni`].filter(Boolean);
    $("#cycle-from-history").textContent = parts.length
      ? `Dallo storico (Salute → Ciclo): ${parts.join(", ")}. Le durate si aggiornano da sole a ogni ciclo.`
      : "Quando lo storico ha un ciclo completo (Salute → Ciclo), le durate si aggiornano da sole.";
  } catch (_) { $("#cycle-from-history").textContent = ""; }
}

async function saveSettings() {
  const start = $("#cycle-start").value;
  const body = {
    context: $("#context").value,
    tickable_calendars: [...document.querySelectorAll("#tickable input:checked")].map((i) => i.value),
    cycle: start ? { start, cycle_length: Number($("#cycle-length").value), period_length: Number($("#period-length").value), confirmed: $("#cycle-confirmed").checked } : null,
  };
  try {
    const saved = await api("/api/settings", { method: "PUT", json: body });
    // Her 16 Dec: say where it is kept; "solo su questo server" is lost at the next restart of Render.
    const where = saved.stored === "supabase" ? "Salvato su Supabase" : "Salvato solo su questo server (si perde al riavvio)";
    $("#save-note").textContent = saved.priority_recalculated
      ? `${where}. Priorità e blocchi ricalcolati.`
      : `${where}, ma il modello non risponde: la priorità si ricalcola al prossimo aggiornamento.`;
    await poll();
  } catch (failure) {
    $("#save-note").textContent = "";
    toast(`Non salvato: ${failure.message === "errore 422" ? "controlla le durate del ciclo (20–45 e 2–10 giorni)" : failure.message}`, { bad: true, ms: 7000 });
  }
}

async function cycleStarted() {
  try {
    await api("/api/cycle/started", { method: "POST" }); await poll(); await loadSettings();
    toast("Segnato: iniziato oggi, e aggiunto allo storico.");
    loadHistory();  // web/health.js (D2-147): drawn again when the Salute page is open
  }
  catch (failure) { toast(failure.message, { bad: true }); }
}

// --- drawing everything --------------------------------------------------------

function render() {
  if (!state) return;
  const bad = Object.entries(state.sources).filter(([key, s]) => key !== "gmail" && s.ok === false).map(([key]) => SOURCE_NAMES[key]);
  const fresh = $("#fresh");
  fresh.className = "fresh" + (bad.length ? " bad" : "");
  const at = (s) => (s.at ? clock(s.at) + ":" + s.at.slice(17, 19) : "mai");
  fresh.replaceChildren(`aggiornato alle ${state.now.slice(11, 19)}`, h("br"),
    bad.length ? ` · errore: ${bad.join(", ")}` : ` · Notion ${at(state.sources.notion)} · Calendar ${at(state.sources.calendar)}`,
    ` · versione ${state.version || "?"}`);
  renderHome();
  renderCalendar();  // calendar.js (D2-072)
  renderSources();
}

// --- the morning call (D2-066): a tap on the briefing opens #buongiorno ----------

async function morningCall() {
  window.history.replaceState(null, "", "#home");
  openChat();
  let note;
  try { note = await api("/api/briefing"); } catch (failure) { addMessage("note", `Briefing non disponibile: ${failure.message}`); return; }
  const text = note.text;
  addMessage("assistant", `${note.title}\n\n${text}`);
  const play = h("button", { class: "btn small", onclick: () => {
    speechSynthesis.cancel();
    const voice = new SpeechSynthesisUtterance(text.replace(/•/g, ""));
    voice.lang = "it-IT";
    speechSynthesis.speak(voice);
  } }, "\u25B6 Ascolta Dani");
  const row = h("div", { class: "msg note" }, play);
  $("#messages").append(row);
  if ("speechSynthesis" in window) {
    try { play.click(); } catch (failure) { /* the browser waits for her tap */ }
  } else { play.remove(); }
  $("#chat-input").placeholder = "Come stai, July?";
}

function route() {
  if (location.hash === "#buongiorno") { morningCall(); }
  // "#salute/ciclo" opens the Salute page at its cycle section (D2-142).
  const [asked, part] = location.hash.slice(1).split("/");
  const page = ["home", "salute", "calendario", "meal", "competenze", "consumi", "impostazioni"].includes(asked) ? asked : "home";
  for (const section of document.querySelectorAll(".page")) section.hidden = section.id !== "page-" + page;
  for (const link of document.querySelectorAll(".nav a")) {
    link.classList.toggle("on", link.dataset.page === page);
    if (link.dataset.page === page) link.setAttribute("aria-current", "page"); else link.removeAttribute("aria-current");
  }
  if (page === "impostazioni") loadSettings().catch((failure) => toast(failure.message, { bad: true }));
  if (page === "impostazioni") loadBriefing().catch(() => {});
  if (page === "impostazioni") loadPages();
  if (page === "calendario" && cal.view) { cal.scrolled = false; requestAnimationFrame(drawCalendar); }
  if (page === "competenze") loadCompetences().catch((failure) => toast(failure.message, { bad: true }));
  if (page === "consumi") loadUsage().catch((failure) => toast(failure.message, { bad: true }));
  window.scrollTo(0, 0);
  if (page === "salute") loadHealth(part).catch((failure) => toast(failure.message, { bad: true }));
}

// --- the Salute page: web/health.js (D2-142, D2-139) ------------------------------

// --- token monitoring (D2-057) -------------------------------------------------

const tokens = (n) => n.toLocaleString("it-IT");

function usageTile(total) {
  return [h("div", { class: "big" }, tokens(total.input + total.output)),
    h("div", { class: "split" }, `entrata ${tokens(total.input)} · uscita ${tokens(total.output)} · ${total.calls} chiamate`)];
}

function usageTable(head, rows) {
  return h("table", { class: "usage-table" },
    h("thead", {}, h("tr", {}, head.map((cell) => h("th", {}, cell)))),
    h("tbody", {}, rows.map((row) => h("tr", {}, row.map((cell) => h("td", {}, cell))))));
}

async function loadUsage() {
  const usage = await api("/api/usage");
  $("#usage-note").textContent = usage.enabled
    ? "Ogni chiamata al modello conta i token di entrata (il prompt) e di uscita (la risposta). Salvati in Notion, database \"Dani — consumo token\"."
    : "Il conteggio dei token non è attivo su questo server.";
  if (!usage.enabled) return;
  $("#usage-today").replaceChildren(...usageTile(usage.today));
  $("#usage-week").replaceChildren(...usageTile(usage.week));
  $("#usage-month").replaceChildren(...usageTile(usage.month));
  // 30 bars, oldest left; a day without calls is an empty slot, not a missing one.
  const byDay = Object.fromEntries(usage.days.map((day) => [day.day, day]));
  const today = new Date(state ? state.now.slice(0, 10) + "T12:00:00" : Date.now());
  const days = [...Array(30)].map((_, n) => {
    const d = new Date(today); d.setDate(d.getDate() - 29 + n);
    const key = d.toISOString().slice(0, 10);
    return byDay[key] || { day: key, input: 0, output: 0, calls: 0 };
  });
  const top = Math.max(1, ...days.map((d) => d.input + d.output));
  $("#usage-chart").replaceChildren(...days.map((d, n) => {
    const total = d.input + d.output;
    const edge = n < 8 ? " start" : n > 21 ? " end" : "";  // keep the tooltip inside the card
    const bar = h("div", { class: "bar" + edge, tabindex: "0", style: `height:${total ? Math.max(2, (total / top) * 100) : 0}%` },
      h("span", { class: "tip" }, `${dateIt(d.day)}: ${tokens(total)} token (entrata ${tokens(d.input)}, uscita ${tokens(d.output)})`));
    bar.setAttribute("aria-label", `${dateIt(d.day)}: ${tokens(total)} token`);
    return bar;
  }));
  $("#usage-chart").after(h("div", { class: "usage-axis" }, h("span", {}, dateIt(days[0].day)), h("span", {}, "oggi")));
  for (const old of document.querySelectorAll(".usage-axis + .usage-axis")) old.remove();
  $("#usage-days").replaceChildren(usage.days.length
    ? usageTable(["Giorno", "Entrata", "Uscita", "Chiamate"], usage.days.map((d) => [dateIt(d.day), tokens(d.input), tokens(d.output), d.calls]))
    : h("p", { class: "muted" }, "Nessuna chiamata negli ultimi 30 giorni."));
  const kinds = Object.entries(usage.by_kind);
  $("#usage-kinds").replaceChildren(kinds.length
    ? usageTable(["Tipo · modello", "Entrata", "Uscita", "Chiamate"], kinds.map(([kind, t]) => [kind, tokens(t.input), tokens(t.output), t.calls]))
    : h("p", { class: "muted" }, "—"));
}

// --- competences (D2-094) ------------------------------------------------------
// A wheel like the "ruota della vita": one slice per area. The end of a slice
// is the level needed for an AI Engineer interview; the filled part is today.
// An area not measured yet has no fill (never a fake 0).

const COMP_COLORS = ["#9E2F5A", "#C2425F", "#3E9B4F", "#2E86C1", "#D0504F", "#E26D5A", "#EE7F4F", "#F2A65A", "#F5C26B", "#E8E39A", "#6E4FA0", "#4C5361"];
const SVG_NS = "http://www.w3.org/2000/svg";
let competences = null;
let compSelected = null;

function svg(tag, attrs = {}, ...kids) {
  const node = document.createElementNS(SVG_NS, tag);
  for (const [name, value] of Object.entries(attrs)) {
    if (name.startsWith("on")) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value);
  }
  for (const kid of kids.flat()) if (kid != null) node.append(kid);
  return node;
}

function wedge(cx, cy, radius, from, to) {
  // a pie slice between two angles (radians, 0 = top, clockwise)
  if (radius <= 0) return "";
  const point = (angle) => [cx + radius * Math.sin(angle), cy - radius * Math.cos(angle)];
  const [x1, y1] = point(from), [x2, y2] = point(to);
  return `M${cx},${cy} L${x1.toFixed(1)},${y1.toFixed(1)} A${radius},${radius} 0 ${to - from > Math.PI ? 1 : 0} 1 ${x2.toFixed(1)},${y2.toFixed(1)} Z`;
}

function compLevel(area) {
  return area.current == null ? "da misurare" : `${area.current} / ${area.target}`;
}

function drawWheel() {
  const areas = competences.areas, count = areas.length;
  const cx = 320, cy = 270, R = 175, step = (2 * Math.PI) / count;
  const root = svg("svg", { viewBox: "0 0 640 540", role: "img", "aria-label": "Ruota delle competenze: livello di oggi contro livello per il colloquio" });
  areas.forEach((area, n) => {
    const from = n * step, to = from + step, color = COMP_COLORS[n % COMP_COLORS.length];
    const share = area.current == null ? 0 : Math.min(1, area.current / area.target);
    const group = svg("g", { class: "comp-slice" + (compSelected === area.id ? " on" : ""), tabindex: "0", role: "button",
      "aria-label": `${area.name}: ${compLevel(area)}`,
      onclick: () => selectArea(area.id), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); selectArea(area.id); } } });
    group.append(svg("path", { d: wedge(cx, cy, R, from, to), fill: color, "fill-opacity": "0.16", stroke: color, "stroke-opacity": "0.55",
      "stroke-dasharray": area.current == null ? "5 4" : "none" }));
    if (share > 0) group.append(svg("path", { d: wedge(cx, cy, R * share, from, to), fill: color, "fill-opacity": "0.9" }));
    group.append(svg("title", {}, `${area.name}: ${compLevel(area)}`));
    // the label sits outside the slice, on its middle line
    const mid = from + step / 2, lx = cx + (R + 18) * Math.sin(mid), ly = cy - (R + 18) * Math.cos(mid);
    const anchor = Math.abs(Math.sin(mid)) < 0.2 ? "middle" : Math.sin(mid) > 0 ? "start" : "end";
    const words = area.name.split(" "), lines = [];
    for (const word of words) {
      if (lines.length && (lines[lines.length - 1] + " " + word).length <= 16) lines[lines.length - 1] += " " + word;
      else lines.push(word);
    }
    const top = Math.cos(mid) > 0.2 ? -(lines.length) * 14 : Math.cos(mid) < -0.2 ? 6 : -((lines.length - 1) * 14) / 2;
    const label = svg("text", { x: lx.toFixed(1), y: (ly + top).toFixed(1), "text-anchor": anchor, class: "comp-label" });
    lines.forEach((line, i) => label.append(svg("tspan", { x: lx.toFixed(1), dy: i ? "1.15em" : "0" }, line)));
    label.append(svg("tspan", { x: lx.toFixed(1), dy: "1.15em", class: "comp-level" }, compLevel(area)));
    group.append(label);
    root.append(group);
  });
  for (const ring of [0.25, 0.5, 0.75, 1]) {
    root.append(svg("circle", { cx, cy, r: R * ring, fill: "none", stroke: "rgba(43,26,36,0.25)", "stroke-width": ring === 1 ? "1.6" : "0.8", "pointer-events": "none" }));
  }
  for (let n = 0; n < count; n++) {
    const angle = n * step;
    root.append(svg("line", { x1: cx, y1: cy, x2: (cx + R * Math.sin(angle)).toFixed(1), y2: (cy - R * Math.cos(angle)).toFixed(1),
      stroke: "rgba(43,26,36,0.3)", "stroke-width": "0.8", "pointer-events": "none" }));
  }
  $("#comp-wheel").replaceChildren(root);
}

function selectArea(id) {
  compSelected = id;
  drawWheel();
  drawAreaTasks();
  drawCompTable();
}

function drawAreaTasks() {
  const area = competences.areas.find((a) => a.id === compSelected);
  if (!area) return;
  $("#comp-area-title").textContent = `Task · ${area.name}`;
  const rows = area.tasks.map((task) => h("div", { class: "item" + (task.done ? " comp-done" : "") },
    h("span", { class: "comp-check", "aria-hidden": "true" }, task.done ? "✓" : ""),
    h("div", { class: "body" }, h("div", { class: "title" }, task.title))));
  const course = area.course
    ? h("p", { class: "muted" }, "Corso: ", area.course.url ? h("a", { href: area.course.url, target: "_blank", rel: "noopener" }, area.course.name) : area.course.name)
    : null;
  $("#comp-tasks").replaceChildren(
    h("p", { class: "muted" }, `Oggi: ${compLevel(area)}${area.measured_on ? ` (misurato il ${dateIt(area.measured_on)})` : ""}.`
      + (competences.focus && competences.focus.id === area.id ? "" : ` ${area.why}`)),
    ...[subtopicBars(area), ...rows, course].filter((part) => part != null));
}

function subtopicBars(area) {
  // D2-098: one bar per part of the area, 0-100, in the order of the file
  const parts = Object.entries(area.subtopics || {});
  if (!parts.length) return null;
  const label = (key) => { const words = key.replace(/_/g, " "); return words[0].toUpperCase() + words.slice(1); };
  return h("div", { class: "comp-subtopics" },
    h("h3", {}, "Sottoargomenti"),
    ...parts.map(([key, score]) => h("div", { class: "comp-subrow", "aria-label": `${label(key)}: ${score} su 100` },
      h("span", { class: "comp-subname" }, label(key)),
      h("div", { class: "comp-bar" }, h("span", { style: `width:${Math.max(0, Math.min(100, score))}%` })),
      h("span", { class: "comp-subscore" }, String(score)))));
}

function drawCompTable() {
  const rows = [...competences.areas].sort((a, b) => a.priority - b.priority).map((area) => {
    const share = area.current == null ? 0 : Math.min(100, (area.current / area.target) * 100);
    const row = h("tr", { class: compSelected === area.id ? "on" : "", tabindex: "0", onclick: () => selectArea(area.id),
      onkeydown: (e) => { if (e.key === "Enter") selectArea(area.id); } },
      h("td", {}, String(area.priority)),
      h("td", {}, area.name),
      h("td", {}, area.current == null ? "—" : String(area.current)),
      h("td", {}, String(area.target)),
      h("td", { class: "comp-barcell" }, h("div", { class: "comp-bar" + (area.current == null ? " todo" : "") }, h("span", { style: `width:${share}%` }))));
    return row;
  });
  $("#comp-table").replaceChildren(h("table", { class: "usage-table comp-table" },
    h("thead", {}, h("tr", {}, ["#", "Area", "Oggi", "Colloquio", "Percorso"].map((cell) => h("th", {}, cell)))),
    h("tbody", {}, rows)));
}

async function loadCompetences() {
  competences = await api("/api/competences");
  $("#comp-goal").textContent = competences.goal;
  $("#comp-note").textContent = `${competences.measured} aree misurate su ${competences.total} · aggiornato ${dateIt(competences.updated)}.`;
  $("#comp-scale").textContent = `Scala: ${competences.scale}`;
  const focus = competences.focus;
  $("#comp-focus").replaceChildren(focus
    ? h("div", { class: "comp-focus" },
        h("div", { class: "comp-focus-name" }, `Inizia da ${focus.name}`),
        h("p", { class: "muted" }, focus.why),
        h("p", { class: "muted" }, h("b", {}, focus.step), focus.next_task ? ` Prossimo task: ${focus.next_task}.` : ""))
    : h("p", { class: "muted" }, "Tutti i livelli per il colloquio sono raggiunti. Candidati!"));
  if (!competences.areas.some((a) => a.id === compSelected)) compSelected = focus ? focus.id : competences.areas[0].id;
  selectArea(compSelected);
}

// --- chat ----------------------------------------------------------------------

const history = [];   // {role, content}: sent back to the server at every turn
let speak = localStorage.getItem("dani-speak") === "1";

function addMessage(role, text) {
  const node = h("div", { class: "msg " + role }, text);
  $("#messages").append(node);
  $("#messages").scrollTop = $("#messages").scrollHeight;
  return node;
}

// D2-056: one short line per read, so she sees where an answer comes from.
function describeRead(read) {
  const a = read.arguments || {};
  const day = (value) => (/^\d{4}-\d\d-\d\d$/.test(value || "") ? dateIt(value) : String(value));
  if (read.tool === "read_calendar") return `calendario ${day(a.start)}–${day(a.end)}`;
  if (read.tool === "read_tasks") return "task" + (a.area ? ` ${a.area}` : "") + (a.contains ? ` “${a.contains}”` : "");
  if (read.tool === "read_projects") return "progetti e obiettivi";
  if (read.tool === "read_page") return `pagina “${a.name}”`;
  return read.tool;
}

function sayAloud(text) {
  if (!speak || !("speechSynthesis" in window)) return;
  speechSynthesis.cancel();
  const utterance = new SpeechSynthesisUtterance(text);
  utterance.lang = "it-IT";
  speechSynthesis.speak(utterance);
}

async function send(text) {
  text = text.trim();
  if (!text) return;
  addMessage("user", text);
  const waiting = addMessage("note", "Dani sta pensando…");
  try {
    const answer = await api("/api/chat", { method: "POST", json: { message: text, history } });
    history.push({ role: "user", content: text }, { role: "assistant", content: answer.reply });
    waiting.remove();
    if (answer.reads && answer.reads.length) addMessage("note", "Ho letto: " + answer.reads.map(describeRead).join(" · "));
    addMessage("assistant", answer.reply);
    sayAloud(answer.reply);
    if (answer.proposal) ({ task: addTaskProposal, park: addTaskProposal, postpone: addTaskProposal, delete: addDeleteProposal }[answer.proposal.kind] || addProposal)(answer.proposal);
    if (answer.plan) addPlanProposal(answer.plan);  // a whole plan, one yes (D2-071)
    if (answer.undo) addUndo(answer.undo);  // tasks already marked Done, one tap to put them back (D2-079)
    if (answer.ask_time) askTime(answer.ask_time);  // D2-121: how long they really took
    if (answer.followup) addFollowup(answer.followup);  // D2-130: one short question after "ho finito"
  } catch (failure) {
    waiting.remove();
    addMessage("note", `Dani non ha risposto: ${failure.message}`);
  }
}

// D2-079: Dani already marked these tasks Done in Notion; "Annulla" puts them back.
function addUndo(record) {
  const buttons = h("div", { class: "row" });
  const close = (text) => { buttons.replaceChildren(h("span", { class: "meta" }, text)); };
  buttons.append(h("button", { class: "btn ghost small", onclick: async () => {
    close("Rimetto com'erano…");
    try {
      const done = await api("/api/undo", { method: "POST", json: { id: record.id } });
      close(done.message);
      poll();
    } catch (failure) { close(`Non annullato: ${failure.message}`); }
  } }, "Annulla"));
  $("#messages").append(h("div", { class: "msg proposal" }, buttons));
  $("#messages").scrollTop = $("#messages").scrollHeight;
}

// A move proposed by Dani: nothing is written until Conferma is pressed.
function addProposal(proposal) {
  const when = (a, b) => `${dateIt(dayOf(a))} ${clock(a)}–${clock(b)}`;
  const buttons = h("div", { class: "row" });
  const card = h("div", { class: "msg proposal" },
    h("b", {}, proposal.title), h("div", {}, `da ${when(proposal.old_start, proposal.old_end)}`),
    h("div", {}, `a ${when(proposal.new_start, proposal.new_end)}`),
    proposal.warnings.map((warning) => h("div", { class: "warn" }, `⚠ ${warning}`)), buttons);
  const close = (text) => { buttons.replaceChildren(h("span", { class: "meta" }, text)); };
  buttons.append(
    h("button", { class: "btn small", onclick: async () => {
      close("Scrivo sul calendario…");
      try {
        const done = await api("/api/confirm", { method: "POST", json: { id: proposal.id } });
        close(done.read_back ? "Fatto: spostato, riletto dal calendario." : "Scritto, ma la rilettura non lo trova ancora.");
        history.push({ role: "user", content: "Confermo." }, { role: "assistant", content: "Spostato." });
        poll();
      } catch (failure) { close(`Non spostato: ${failure.message}`); }
    } }, "Conferma"),
    h("button", { class: "btn ghost small", onclick: async () => {
      await api("/api/reject", { method: "POST", json: { id: proposal.id } }).catch(() => {});
      close("Rifiutata: non ho cambiato nulla.");
      history.push({ role: "user", content: "No, non spostarlo." });
    } }, "Rifiuta"));
  $("#messages").append(card);
  $("#messages").scrollTop = $("#messages").scrollHeight;
}

// A new Notion task proposed by Dani: nothing is written until Conferma is pressed.
// D2-130: "hai finito anche quello?" / "vuoi anticipare Y?" — the question is Dani's
// message, here only Sì / No. A yes to the first can bring the second.
function addFollowup(followup) {
  addMessage("assistant", followup.reply);
  if (followup.plan) addPlanProposal(followup.plan);
  if (!followup.proposal) return;
  const buttons = h("div", { class: "row" });
  const close = (text) => { buttons.replaceChildren(h("span", { class: "meta" }, text)); };
  buttons.append(
    h("button", { class: "btn small", onclick: async () => {
      close("Scrivo sul calendario…");
      try {
        const done = await api("/api/confirm", { method: "POST", json: { id: followup.proposal.id } });
        close(done.message);
        history.push({ role: "user", content: "Sì." }, { role: "assistant", content: done.message });
        poll();
        if (done.followup) addFollowup(done.followup);
      } catch (failure) { close(`Non fatto: ${failure.message}`); }
    } }, "Sì"),
    h("button", { class: "btn ghost small", onclick: async () => {
      await api("/api/reject", { method: "POST", json: { id: followup.proposal.id } }).catch(() => {});
      close("Ok, resta com'è.");
      history.push({ role: "user", content: "No." });
    } }, "No"));
  $("#messages").append(h("div", { class: "msg proposal" }, buttons));
  $("#messages").scrollTop = $("#messages").scrollHeight;
}

function addTaskProposal(proposal) {
  const details = [];
  if (proposal.area) details.push(`area ${proposal.area}`);
  if (proposal.deadline) details.push(`scadenza ${dateIt(proposal.deadline)}`);
  if (proposal.duration_minutes) details.push(`${proposal.duration_minutes} min`);
  const buttons = h("div", { class: "row" });
  const card = h("div", { class: "msg proposal" },
    h("b", {}, proposal.title),
    h("div", {}, proposal.kind === "park" ? "in Parcheggio idee · non va in calendario"
      : proposal.kind === "postpone" ? `ripianificato da ${dateIt(proposal.from_day)}`
        + (proposal.remove.length ? ` · tolgo ${proposal.remove.length} blocchi già in calendario` : "")
      : `nuovo task in Notion${details.length ? " · " + details.join(" · ") : ""}`),
    proposal.warnings.map((warning) => h("div", { class: "warn" }, `⚠ ${warning}`)), buttons);
  const close = (text) => { buttons.replaceChildren(h("span", { class: "meta" }, text)); };
  buttons.append(
    h("button", { class: "btn small", onclick: async () => {
      close("Scrivo su Notion…");
      try {
        const done = await api("/api/confirm", { method: "POST", json: { id: proposal.id } });
        close(done.message ? done.message : proposal.kind === "park" ? "Fatto: parcheggiata, riletta da Notion."
          : done.read_back ? "Fatto: creato, riletto da Notion." : "Scritto, ma la rilettura non lo trova ancora.");
        history.push({ role: "user", content: "Confermo." }, { role: "assistant", content: proposal.kind === "park" ? "Idea parcheggiata." : "Task creato." });
        poll();
      } catch (failure) { close(`Non creato: ${failure.message}`); }
    } }, "Conferma"),
    h("button", { class: "btn ghost small", onclick: async () => {
      await api("/api/reject", { method: "POST", json: { id: proposal.id } }).catch(() => {});
      close("Rifiutata: non ho scritto nulla.");
    } }, "Rifiuta"));
  $("#messages").append(card);
  $("#messages").scrollTop = $("#messages").scrollHeight;
}

// A study block she accepted: nothing is written until Conferma is pressed.
function addBlockProposal(proposal) {
  const buttons = h("div", { class: "row" });
  const card = h("div", { class: "msg proposal" },
    h("b", {}, proposal.title),
    h("div", {}, `${dateIt(dayOf(proposal.start))} ${clock(proposal.start)}–${clock(proposal.end)} · calendario studio`),
    proposal.why ? h("div", { class: "meta" }, proposal.why) : null,
    proposal.warnings.map((warning) => h("div", { class: "warn" }, `⚠ ${warning}`)), buttons);
  const close = (text) => { buttons.replaceChildren(h("span", { class: "meta" }, text)); };
  buttons.append(
    h("button", { class: "btn small", onclick: async () => {
      close("Scrivo sul calendario…");
      try {
        const done = await api("/api/confirm", { method: "POST", json: { id: proposal.id } });
        close(done.read_back ? "Fatto: creato, riletto dal calendario." : "Scritto, ma la rilettura non lo trova ancora.");
        poll();
      } catch (failure) { close(`Non creato: ${failure.message}`); }
    } }, "Conferma"),
    h("button", { class: "btn ghost small", onclick: async () => {
      await api("/api/reject", { method: "POST", json: { id: proposal.id } }).catch(() => {});
      close("Rifiutata: non ho scritto nulla.");
    } }, "Rifiuta"));
  $("#messages").append(card);
  $("#messages").scrollTop = $("#messages").scrollHeight;
}

// Events Dani proposes to delete (D2-073): the list is her message above;
// nothing is deleted until Cancella is pressed.
function addDeleteProposal(proposal) {
  const buttons = h("div", { class: "row" });
  const card = h("div", { class: "msg proposal" },
    h("b", {}, proposal.events.length === 1 ? "1 evento da cancellare" : `${proposal.events.length} eventi da cancellare`), buttons);
  const close = (text) => { buttons.replaceChildren(h("span", { class: "meta" }, text)); };
  buttons.append(
    h("button", { class: "btn small", onclick: async () => {
      close("Cancello dal calendario…");
      try {
        const done = await api("/api/confirm", { method: "POST", json: { id: proposal.id } });
        close(done.message);
        history.push({ role: "user", content: "Confermo." }, { role: "assistant", content: done.message });
        poll();
      } catch (failure) { close(`Non cancellato: ${failure.message}`); }
    } }, "Cancella"),
    h("button", { class: "btn ghost small", onclick: async () => {
      await api("/api/reject", { method: "POST", json: { id: proposal.id } }).catch(() => {});
      close("Annullato: non ho cancellato nulla.");
      history.push({ role: "user", content: "No, non cancellarli." });
    } }, "Annulla"));
  $("#messages").append(card);
  $("#messages").scrollTop = $("#messages").scrollHeight;
}

// A whole plan (D2-071): the day-by-day text is Dani's message above; here
// only the two buttons. Nothing is written until Conferma tutto is pressed.
function addPlanProposal(plan) {
  const buttons = h("div", { class: "row" });
  const card = h("div", { class: "msg proposal" },
    h("b", {}, `${plan.blocks.length} ${plan.blocks.length === 1 ? "blocco nuovo" : "blocchi nuovi"} nel calendario studio`), buttons);
  const close = (text, ...more) => { buttons.replaceChildren(h("span", { class: "meta" }, text), ...more); };
  const confirm = () => h("button", { class: "btn small", onclick: async () => {
    close("Scrivo sul calendario…");
    try {
      const done = await api("/api/confirm", { method: "POST", json: { id: plan.id } });
      close(done.message);
      history.push({ role: "user", content: "Confermo tutto." }, { role: "assistant", content: done.message });
      poll();
    } catch (failure) {
      // The blocks already created left the plan on the server: a retry creates only the rest.
      close(`Non finito: ${failure.message}.`, confirm());
    }
  } }, "Conferma tutto");
  buttons.append(confirm(),
    h("button", { class: "btn ghost small", onclick: async () => {
      await api("/api/reject", { method: "POST", json: { id: plan.id } }).catch(() => {});
      close("Dimmi cosa cambiare, a voce o per scritto: ti rimando il piano.");
      $("#chat-input").focus();
    } }, "Cambia qualcosa"));
  $("#messages").append(card);
  $("#messages").scrollTop = $("#messages").scrollHeight;
}

// Voice in: Whisper through the server when it is set up, otherwise the
// browser's own dictation. Both end by sending the text like a typed message.
let recorder = null, recognition = null;

async function toggleMic() {
  const mic = $("#mic");
  if (recorder) { recorder.stop(); return; }
  if (recognition) { recognition.stop(); return; }
  if (state && state.chat.whisper && navigator.mediaDevices && window.MediaRecorder) {
    let stream;
    try { stream = await navigator.mediaDevices.getUserMedia({ audio: true }); }
    catch (_) { addMessage("note", "Microfono non disponibile (serve il permesso, e https fuori da questo Mac)."); return; }
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (event) => chunks.push(event.data);
    recorder.onstop = async () => {
      const type = recorder.mimeType || "audio/webm";
      recorder = null; mic.classList.remove("rec");
      stream.getTracks().forEach((track) => track.stop());
      const note = addMessage("note", "Trascrivo…");
      try {
        const result = await api("/api/transcribe", { method: "POST", headers: { "Content-Type": type }, body: new Blob(chunks, { type }) });
        note.remove(); send(result.text);
      } catch (failure) { note.textContent = `Non ho capito l'audio: ${failure.message}`; }
    };
    recorder.start(); mic.classList.add("rec");
    return;
  }
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) { addMessage("note", "Questo browser non ha la dettatura. Usa Chrome o Safari, oppure collega Whisper."); return; }
  recognition = new Recognition();
  recognition.lang = "it-IT";
  recognition.onresult = (event) => send(event.results[0][0].transcript);
  recognition.onerror = (event) => addMessage("note", `Dettatura non riuscita (${event.error}).`);
  recognition.onend = () => { recognition = null; mic.classList.remove("rec"); };
  recognition.start(); mic.classList.add("rec");
}

function openChat() {
  $("#chat").hidden = false; $("#chat-open").hidden = true; $("#chat-input").focus();
  if (!$("#messages").children.length) addMessage("assistant", "Eccomi, July. Dimmi cosa ti serve: la giornata, la settimana, un piano. Non cambio niente senza il tuo sì.");
}

function setupChat() {
  const panel = $("#chat"), open = $("#chat-open");
  open.addEventListener("click", openChat);
  $("#chat-close").addEventListener("click", () => { panel.hidden = true; open.hidden = false; speechSynthesis && speechSynthesis.cancel(); });
  $("#chat-form").addEventListener("submit", (event) => { event.preventDefault(); const input = $("#chat-input"); send(input.value); input.value = ""; });
  $("#mic").addEventListener("click", toggleMic);
  const speakButton = $("#speak");
  speakButton.setAttribute("aria-pressed", String(speak));
  speakButton.addEventListener("click", () => {
    speak = !speak; localStorage.setItem("dani-speak", speak ? "1" : "0");
    speakButton.setAttribute("aria-pressed", String(speak));
    if (!speak && "speechSynthesis" in window) speechSynthesis.cancel();
  });
}

// --- start -----------------------------------------------------------------------

window.addEventListener("hashchange", route);
$("#save").addEventListener("click", saveSettings);
$("#refresh-all").addEventListener("click", () => refresh("all"));
$("#cycle-started").addEventListener("click", cycleStarted);
// D2-142: the Oggi cycle card opens its section of the Salute page (not when she taps the button inside it).
$("#cycle-card").addEventListener("click", (event) => { if (!event.target.closest("button")) location.hash = "#salute/ciclo"; });
// Design review 15 Dec: each Oggi card opens its own place (her video); a tap on a button inside does not.
$("#sleep-card").addEventListener("click", (event) => { if (!event.target.closest("input, button")) location.hash = "#salute/sonno"; });
$("#supplements-card").addEventListener("click", () => { location.hash = "#salute/integratori"; });
$("#books-card").addEventListener("click", () => { location.hash = "#salute/lettura"; });
setupChat();
// Draw the last saved state at once, so the app is never blank while the server
// wakes up (Render free can take a minute after a deploy); poll() then replaces it.
// The service worker (sw.js) opens the app from the phone's copy; after a deploy
// it says so once, and "Ricarica" loads the new version.
if ("serviceWorker" in navigator) {
  let told = false;
  navigator.serviceWorker.addEventListener("message", (event) => {
    if (event.data !== "dani-updated" || told) return;
    told = true;
    toast("C'è una versione nuova di Dani.", { action: "Ricarica", onAction: () => location.reload(), ms: 20000 });
  });
  navigator.serviceWorker.register("/sw.js").catch(() => { /* no copy: the app just loads from the network */ });
}

// After DOMContentLoaded, so calendar.js (loaded after this file) is there too.
window.addEventListener("DOMContentLoaded", () => {
  setupHealthPeriod();  // web/health.js
  showSavedState();
  route();
  poll();
  setInterval(poll, POLL_MS);
  loadCards().catch(() => {});
  setInterval(() => loadCards().catch(() => {}), CARDS_MS);
});

function showSavedState() {
  let saved = null;
  try { saved = JSON.parse(localStorage.getItem(SAVED_STATE) || "null"); } catch (_) { /* a broken copy is ignored */ }
  if (!saved || !saved.sources || !saved.now) {
    $("#fresh").textContent = "mi collego a Dani…";
    return;
  }
  state = saved;
  try { render(); } catch (_) { state = null; return; }  // an old shape from a previous version: wait for the server
  $("#fresh").replaceChildren(`dati salvati delle ${state.now.slice(11, 16)}`, h("br"), " · mi collego a Dani…");
}
