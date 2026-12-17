# Dani 2.0 roadmap — V5 (source of truth)

This file is the **source of truth** for the roadmap. The Notion page
"Dani 2.0 roadmap" is a copy that the agent updates every time a step closes
(see `AGENTS.md`).

**V5, 4 November 2026.** V4 still had 26 steps, and the thing I actually need
(I talk to Dani and it organises my week) arrived only in mid-December, after a
free-time algorithm, a memory document and an idempotency layer. V5 builds Dani
the way a planning assistant already works in a chat: a system prompt with my
rules, a few typed tools that read and write Notion and Google Calendar, and the
model doing the reasoning. The code checks what the model proposes, and nothing
is written without my yes. Ruud's feedback of 3 November still holds: real
Notion data first, plain tool descriptions first, a skill only if measured to
help (now M12).

## What Dani is for

**Final goal.** Dani is my own AI, trained on my needs and my life goals. It
organises my tasks, does the ones it can do itself, writes and calls for me,
keeps my shopping list, keeps me on track, and has a personality I can chat
with.

**Goal for 13 November (Sprint 3 demo).** A working app I can talk to, by text
or by voice. Dani reads my plan (my Tasks in Notion) and all my Google
calendars, follows my planning rules, and organises things for me: "move
Thursday's call to 4 pm", "plan my free time on Wednesday", "new task: …". It
always shows me the change first and writes it only after my yes.

**December goal.** The same app, reliable on a real week: it respects all my
rules, says what slips and how far when something moves, and I can prove with
an evaluation set that it still works after every change.

**Why this is worth building.** The same pattern — an assistant that reads a
company's own tools, follows its rules and asks before it writes — is a service
I can offer to small companies (MG Integration). Every step below is a skill I
can sell: API integrations, typed data models, tool design, confirmation and
read-back, evaluations, deploy.

## How the IDs work

- Every step has one change, one output and one pass/fail check. It is marked
  ✅ only with a date and a commit.
- Steps are numbered in the order they are built: D2-024, D2-025, D2-026 …
  No letter suffixes.
- **Done IDs never change** (commits and evidence point to them).
- To add a step, insert it where it belongs and renumber only the ⬜ steps
  after it. Record the change in "Changes" at the bottom.
- Steps of Sprint 4–5 get IDs when the sprint starts, after the demo.

## How I study now

The theory comes inside the build, not before it. Each step starts with 20–30
minutes on exactly the concept the step needs (NotebookLM, notes by hand), then
the build, then 10 minutes in which I explain it out loud. The rest of each
topic — the parts the project does not use but a teacher can ask about — goes
into one review-and-quiz slot per week. A step closes when the code works; the
study objective closes when I pass its oral check. `docs/STUDY-PLAN.md` will be
rewritten on this model after F5 and the pending quizzes.

## Status

| Field | Value |
|---|---|
| Done | D2-001 to D2-023, D2-051 (7 Oct–11 Nov 2026). Gates M01, M02, M03 passed in code |
| **Active** | **D2-132** — a morning sentence on WhatsApp; first step: choose the channel with her (Decision Log). 15 Dec, her decision: new features restart; D2-131 stays open as checks she does gradually in real use, and no longer freezes the ⬜ rows. In parallel (another session, her decision): **D2-133** — the "Oggi" cards, 🟡 built; then D2-134 (sleep selector). In this session (her decision, 15 Dec): **D2-142**, the "Salute" page; D2-141 (phase dates) built here before the merge. Another session (her decision, 16 Dec): **D2-153**, the MCP server "Dani" for Claude and the iPhone widget, 🟡 built |
| Then | V1 closes with D2-055. Next: M17 — Dani plans my whole life (D2-056 to D2-061) |
| After the demo | Walk-throughs of the 🟡 rows (suspended 11 Nov, my decision), D2-038 (secrets on Render), D2-024a (secret guard) |
| Target | Gate M09, the app demo, by Friday 13 November |
| Study objectives to review | F1 Testing (oral check pending), D-A on M01–M03, F2, F3 |
| Built outside the order | 5 Nov: MVP `dashboard.html` on real Notion and iCal data. 10 Nov: live dashboard v2, D2-039 to D2-045 (built and tested, review with me pending) |

## Done (7 October – 3 November)

| Milestone | What works | Steps | Commits |
|---|---|---|---|
| M00 — Product contract | New repository, vision, first MVP; December/later split confirmed by Olga | D2-001–D2-005 | `b74f59f` |
| M01 — LLM bootstrap | One request to DeepSeek; key in `.env`; the answer is validated with pydantic | D2-006–D2-010 | `b74f59f` `2a0d23f` `75d461a` `60634bc` `52ab164` |
| M02 — A Python function as an LLM tool | The model asks for `read_tasks`, my code runs it once, the result goes back; wrong arguments return an error | D2-011, D2-011a, D2-012–D2-015 | `3e5b345` `a756c88` `f860948` `5254892` `5bd7d7e` `6da6130` |
| M03 — First three-tool agent | Read → prioritise → validate in a bounded loop, behind a written skill; honest failure, nothing invented | D2-016, D2-017, D2-017a, D2-018–D2-020 | `cda5ca0` `4e40ec6` `42ebe5c` `c97aa5e` `7ee4b32` `e308727` |
| M03 — Test review | Every test says what it proves; 100% line and branch coverage; 432/433 mutants killed | D2-020a | `1600df5` |
| M04 — Trace | Each run has a run ID and timestamps; each tool call is recorded; secrets are redacted | D2-021–D2-023 | `a319f85` `3696a21` `b1563af` |

## Sprint 3 (5–13 November) — the working app

Order of build: read first, then chat, then write, then the app around it.
Each milestone is usable on its own from the terminal before the next starts.

### M05 — Dani reads my plan from Notion · study: D-F, F2

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-024 | Task model with the fields planning needs: title, area, status, deadline, duration | Typed Task objects | A task with a missing or wrong field fails with a clear error | ↪ MVP 5 Nov (`models.py`) |
| D2-025 | Notion integration shared only with my Tasks database, token in `.env`; `notion_client.py` reads my open tasks; one real answer saved, with private data removed, as a test fixture | Real tasks + offline fixture | Tests run without internet; the secret scan passes | ↪ MVP 5 Nov (`notion_client.py`) |
| D2-026 | `read_tasks` reads Notion instead of the three fake tasks; its description stays the same | Answers on my real tasks | "What do I have to do this week?" is answered on my real tasks; the trace shows the model picked the tool from its description | ↪ MVP 5 Nov + D2-042 |

**Gate M05:** Dani answers on my real Notion tasks.

### M06 — Dani reads my calendars · study: D-F

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-027 | Google service account, key in `.env`; my calendars shared with it; `gcal_client.py` lists the events of all my calendars in a time range | My real events | The events of one real day match Google Calendar | ↪ D2-046 |
| D2-028 | Amsterdam time and repeating events expanded one by one over 14 days; one real answer saved as a fixture | Event list | A weekly event appears every week in the window; times are right across the winter-time change | ↪ MVP 5 Nov (`ical_client.py`) |
| D2-029 | `read_calendar(start, end)` tool for the model | Answers on my calendar | "What do I have on Tuesday?" lists lessons, shifts and blocks correctly | ↪ D2-045 (week in the prompt, no tool yet) |

**Gate M06:** Dani knows my real week.

### M07 — I chat with Dani, with my rules · study: D-A, F6

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-030 | `rules.md` — my planning rules (days, fixed commitments, load, cycle phase, how to move things) — loaded into the system prompt | Rules in the prompt | A test checks the prompt is built from the file; changing the file changes the prompt | ↪ D2-040, D2-045 (context from Settings) |
| D2-031 | FastAPI server: `POST /api/chat` keeps the conversation and runs the tool loop | Chat over HTTP | A request returns Dani's answer; tests use a fake client, never the real API | ↪ D2-043, D2-045 (no tool loop yet) |
| D2-032 | Five test questions with the facts Dani must give, and one command that runs them | Pass/fail summary | A deliberate break makes it fail | 🟡 10 Nov `fdb87e5` |

**Gate M07:** I can chat with Dani about my real week from the terminal, and
one command tells me whether it still works.

### M08 — Dani changes things after my yes · study: D-F, F5

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-033 | `propose_change` tool: create, move or delete a calendar event, or create a Notion task. It only saves a pending proposal and shows it to me | Proposal preview | Calendar and Notion are unchanged after a proposal | ↪ D2-046 |
| D2-034 | Overlap check in code: a proposal that falls on a fixed commitment (lesson, shift, appointment, Sunday) is flagged, never silently accepted | Flagged conflicts | A move onto a shift is flagged in a test | ↪ D2-046 |
| D2-035 | `POST /api/confirm` applies the proposal — no notifications, only the single occurrence of a repeating event — then reads it back | Real change after my yes | The read-back matches the preview; confirming twice changes nothing more | ↪ D2-046 |

**Gate M08:** "move the call to 4 pm" moves it, only after I said yes.

### M09 — The app, with voice · study: F7

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-036 | The PWA front-end of the first Dani (`planner` repo, `web/`) copied into `web/`: lock screen, day view and styles kept; the capture bar replaced by a chat that calls `/api/chat` and shows Confirm / Reject | App running locally | Build is green; a full conversation with a confirmed move works in the browser | ↪ D2-044 (new front-end) |
| D2-037 | Voice: `POST /api/transcribe` sends the recording to Whisper; a microphone button in the chat | Voice request | A test recording gives the right text; the text goes into the chat | ↪ D2-045, D2-051 |
| D2-038 | Online on Render: one service serves the API and the built front-end, protected by a PIN/key | Online Dani | Without the key there is no answer; the five M07 cases pass online | ⬜ |

**Gate M09 — the demo (13 November):** from the app on my phone I say "move
Thursday's call to 4 pm" or "plan my free time on Wednesday"; Dani reads Notion
and my calendars, proposes, and after my yes the change is in my calendar.

### Dashboard v2 — live, multi-page, with chat (10 November, my decision)

Built on the Notion and iCal links of the 5 Nov MVP, before closing D2-024.
🟡 = built, tests green, checked in the browser; closed only after I have
walked through the code and can explain it.

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-039 | `cycle.py`: phase estimate from start date, mean cycle and period length; "in arrivo" when the expected start has passed unconfirmed | Phase on the Home page | One test per phase, per refusal, and for cycles after a confirmed one | 🟡 |
| D2-040 | `store.py`: my private settings (context, cycle, tickable calendars, hidden events) in `data/settings.json`, outside git | Settings that survive a restart | A broken file is refused; write then read gives the same settings | 🟡 |
| D2-041 | `notion_client.mark_done`: PATCH Status = Done on one page, with read-back | A ticked task is Done in Notion | Fake HTTP: only Status is sent; an answer that is not Done raises | 🟡 |
| D2-042 | `live.py`: cache of tasks and events, refresh with time and ok/error per source, LLM priority only when tasks or context change | "aggiornato alle HH:MM:SS" | A failing source keeps the last data; the priority is asked once | 🟡 |
| D2-043 | `server.py` (FastAPI): state, refresh, tick, settings, cycle, PIN | The API behind the page | Every endpoint tested with fake sources, accepted case and each refusal | 🟡 |
| D2-044 | `web/`: Home, Calendar (week grid), Meal prep (placeholder), Settings; tick with 5 s of undo | The dashboard on Mac and phone | Browser check on real data at desktop and 375 px width | 🟡 |
| D2-045 | Chat bubble: `POST /api/chat` with my context and the week's data, read-only; voice in (Whisper if a key is set, else browser dictation) and spoken answers | I talk with Dani | Fake model: context and data are in the prompt; the chat never writes | 🟡 |
| D2-046 | Google Calendar through the API with a service account (`gcal_client.py`): events read live; a ticked event is deleted; the chat proposes a move (`propose.py`) and `POST /api/confirm` applies it after my yes | Real calendar changes | Fake HTTP: only the single occurrence, no notifications, read-back; a shift cannot be moved; the calendar is unchanged after a proposal. Real read checked; the first real write is mine | 🟡 |

Overlap with the Sprint 3 rows: D2-030 (my context in the prompt, edited from
Settings instead of `rules.md`), D2-031 (chat over HTTP, without the tool loop
yet), D2-036 (a new front-end instead of the old PWA) and D2-037 (Whisper
endpoint, inactive until `OPENAI_API_KEY` exists) are partly covered. D2-046
merges D2-027 and D2-033–D2-035. Decision Logs:
`docs/DECISION-LOG-dashboard-v2.md`.

### Sprint 3 finish (10–13 November) — what is still missing for the demo

Revised on 10 Nov after the dashboard v2: most ⬜ rows of M05–M09 are now
covered (marked ↪ above). What the demo still needs, in build order.
**11 Nov, my decision:** the daily 15-minute walk-throughs of the 🟡 rows are
suspended until after the demo — closing V1 comes first. The rows stay 🟡 and
the review happens in Sprint 4.

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-047 | Work shifts from Eitje: its `webcal://` subscription link in `GCAL_ICS_URL` (`.env`), `ical_client.to_https` swaps the scheme; the calendar is fixed (not tickable) | My shifts in the week | Tests: a webcal link is downloaded over https, https unchanged. Real: 4 shifts this week read, 0 planner blocks on a shift | 🟡 |
| D2-048 | Day rules in the planner: blocks start at 09:30 (morning routine, gym and commute end then, in calendar or not); on a day with a shift (an event in a work calendar, `lavoro`/Eitje) blocks end at 16:00 — from 16:00 she gets ready for the 17:00 shift — otherwise at 20:00 | Blocks that respect my real day | Tests: a shift day has no block after 16:00; a day without a shift keeps 20:00; no block before 09:30; a lesson does not cut the day to 16:00 | 🟡 10 Nov `09a1562` |
| D2-049 | Saving the Settings acts at once: `PUT /api/settings` re-asks the priority with the new context, so the dashboard shows the new priorities and blocks without waiting for the periodic refresh | New context, new plan, immediately | Tests: the save re-asks the priority with the new context; a priority failure does not lose the save | 🟡 10 Nov `a1e125a` |
| D2-050 | Click an event in the dashboard to act on it: the click opens the chat with the event reference and time prefilled, so I can say "riprogrammalo" or "questo blocco mi serve libero"; a move stays proposal → my yes → write; fixed calendars (shifts, lessons) stay fixed | Event actions from the calendar | Browser check: a click fills the chat with the right event; a move of a shift is still refused (existing propose tests) | 🟡 10 Nov `1c740f7` |
| D2-051 | Fontys as a fixed calendar: the link turned out to be the Canvas feed (`fhict.instructure.com`) — course deadlines and appointments, not lessons (lessons already live in the Università Google calendar). Feed added to `GCAL_ICS_URL`; iCal text escaping (RFC 5545) now removed from names and titles | Fontys deadlines in the week | Real: the 13 Nov Portfolio Check-in appears from the feed, calendar fixed (not tickable); all-day deadlines take no planner slot; 287 tests green | ✅ 11 Nov `a0218c7` |
| D2-052 | A planner block can be accepted or rejected: Accept shows a preview, after my yes the event is created in the study calendar and read back; Reject hides the block | Blocks in my calendar | Calendar unchanged after a preview; read-back matches; a rejected block is not proposed again | 🟡 10 Nov `fc82993` |
| D2-053 | A proposed block can be moved before I accept it; the new time goes through the same checks as `propose.py` (Sunday, overlap, fixed calendars) | Blocks where I want them | A move onto a shift is flagged in a test | 🟡 10 Nov `fc82993` |
| D2-054 | Whisper live: `OPENAI_API_KEY` in `.env`, the existing `/api/transcribe` used with a real recording | I talk to Dani | A real recording gives the right text in the chat | ✅ 23 Nov `bca6840` |
| D2-055 | New task from the chat: "new task: …" makes Dani propose a Notion task (title, area, deadline, duration) as a preview; after my yes `/api/confirm` creates it in my Tasks database and reads it back. An area that is not one of mine is refused, so no new option is silently added to the database | Tasks born in the chat | Notion unchanged after a preview; the read-back matches; a missing title and an unknown area are refused; confirming twice changes nothing more. Real: the model proposed the task from the chat in the browser; my first real Confirm closes the row | 🟡 11 Nov `ff6ee81` |

D2-032 (five evaluation cases, one command) is built (🟡 10 Nov). Moved after
the demo (11 Nov, my decision): D2-038 (the live app online with a PIN — today
the static Cloudflare snapshot is the online piece) and D2-024a (secret guard).

## M17 — Dani plans my whole life, like Claude does (23 November, my decision)

When I plan with Claude, Claude looks things up itself — my life plan, my
areas, my projects, my tasks, my calendars months ahead — and reasons from the
long term down to today. Dani today gets one prepared sheet (this week, open
tasks, the Settings text) and cannot ask for more: the tool loop of D2-029 /
D2-031 was never built. M17 builds it, then plans top-down on four levels:
**life** (years) → **months** (active projects and deadlines) → **week** (the
focus I choose on Sunday) → **day** (programme, how I feel, cycle phase).

Sources of the picture: the Notion page "piano di vita", the area pages
(University, Carriera / ICT, MG Integration, Personal), the Projects & Goals
database, the Tasks database, all my Google calendars, and the roadmaps of my
running projects: the two Fontys projects **AMEXIO** (team module, tasks
`AMX-…` in Tasks) and **Betsy** (page "Betsy — Plan, study method and
roadmap"), and **Dani** itself (this file; tasks `D2-…` in Tasks) — Dani plans
its own build steps like any other project. MG Integration has no roadmap or
tasks yet (the offer is still changing); its main project now is a scouting
agent that finds companies to interview, to validate how much demand there is
for AI automation — it enters Dani's picture as context only.

The model is measured while building, not decided up front: the tool loop
talks to any OpenAI-compatible provider, so switching from DeepSeek to another
model is a key and a base URL, and the evaluations (D2-032) run per model.

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-056 | Read tools for the model and the tool loop in the chat: `read_calendar(start, end)` on any period, `read_tasks(filters)` (all areas and projects: AMEXIO, Betsy, Dani, job search…), `read_projects()`, `read_page(name)` for the life plan, the area pages and the project roadmaps (an allow-list, nothing else in Notion). Dani decides what to read; read-only | Dani looks things up itself | Fake model and sources: the loop runs the requested tool, returns the result, stops after a bounded number of rounds; an unknown tool or page is refused. Real: "cosa ho a metà dicembre?" and "come va la ricerca lavoro?" answered right, the trace shows which tools ran | 🟡 23 Nov — built, 337 tests green; the real check needs the Projects database and the pages shared with the Notion integration |
| D2-057 | Token monitoring: every model call counts its input and output tokens (`usage.py`, a wrapper around the model client, by kind: chat or priority); totals per day, model and kind saved in the Notion database "Dani — consumo token" (the Render disk is wiped on restart) and reloaded at start; a "Consumi" page with today, 7 and 30 days, tokens per day and the detail tables | I see what Dani costs | Fake client: tokens are added per day, model and kind; a row is created once then updated; a failed save is retried; `/api/usage` is behind the PIN. Browser: the page at desktop and 375 px. Real: after a chat, the row appears in Notion | ✅ 24 Nov `0d62960` — real: the 24 Nov row (priority, deepseek-flash) is in Notion and the Consumi page shows it |
| D2-058 | My life context in a Notion page I own, "Dani — chi sono e come pianifico" (M14 pulled forward; a page instead of a file in git: I correct it from the phone, Notion keeps its history, and the Render disk is wiped on restart): who I am, goals per horizon, active projects, planning rules, invested free time. Re-read every minute (`context.py`), always in the system prompt before the Settings text; Settings shows whether it was read. `page_text` now reads inside toggles and nested lists (the life plan is written in toggles) | The life plan in every answer | Tests: the page text is in the chat prompt; a failed read keeps the last good text; toggles are opened, sub-pages never. Real: after `NOTION_CONTEXT_PAGE_ID` is set, Settings says the page was read and an answer uses a rule from it | 🟡 24 Nov — built; draft page written from my Notion (to correct: the "da confermare" lines) |
| D2-059 | Top-down planning: "pianificami dicembre" gives first the month's goals per area and project (AMEXIO, Betsy, Dani, job search), then the weeks, then blocks. Free time is planned too, and invested: reading (the "To Read" / "Reading" items of the grande piano), courses and the other growth goals of the life plan, never left as an empty gap; every block goes through preview → yes → calendar and the existing checks (Sunday, shifts, 16:00, overlap) | A month plan from my goals | Evaluation cases: the plan names the real deadlines, no block on a Sunday or a shift; calendar unchanged before my yes | 🟡 24 Nov — built: `propose_plan` (up to 20 blocks, each confirmed alone, created in the study calendar), the planning method in the prompt, the day rules as warnings (09:30, 16:00 on shift days, 20:00, 7 hours, Sunday, overlaps with events and with other blocks), `python3 evals.py --plan` checks the blocks by code and `--model/--base-url` measures another model. Real: run the planning evals with the key and ask "pianificami dicembre" in the app |
| D2-060 | Sunday check-in: Dani asks "su cosa ti vuoi concentrare questa settimana?", saves my answer as the week's focus (in Notion, because the Render free disk is wiped on every restart) and proposes next week's blocks | A week that starts from my focus | The focus survives a restart; next week's proposal names it; nothing written before my yes | 🟡 24 Nov — built: Notion database "Dani — focus della settimana" (one row per Monday), `focus.py`, `GET/PUT /api/focus`, a Home card that asks on Sunday about next week (any other day about this week if it has no focus), "Proponimi la settimana" sends the focus to the chat planner (D2-059); the focus is in every chat prompt. Real: after `NOTION_FOCUS_DB_ID` on Render, a saved focus survives a restart |
| D2-061 | Morning briefing: today's programme, "Giulia, oggi come stai?", cycle phase, the week's goals, as a notification on my phone; a free scheduled job calls Dani every morning, which also wakes Render before I open the app | A message every morning | The text is built by a tested pure function; the endpoint refuses a call without the key; a real notification arrives on my phone | 🟡 24 Nov — built: `briefing.py` (pure text, no model: programme, proposed blocks, 3 priorities, cycle phase, week focus, "oggi come stai?", Sunday asks for next week's focus), `GET /api/briefing`, `POST /api/briefing/send` (behind the PIN, once per day), `notify.py` through ntfy (off until `NTFY_TOPIC`), the GitHub Actions schedule `morning-briefing.yml` (05:30 UTC, off until the secrets `DANI_URL`, `DANI_PIN`; runs from `main`), a preview with "Invia adesso" in Settings. Real: the ntfy app on my phone receives it |

**Gate M17:** I ask Dani "pianificami le prossime settimane" and it answers
from my life plan, my projects and my real calendars, the way Claude does; on
Sunday it asks me for the week's focus, and every morning I get the briefing.

## Dani V1 — one agent, finished first (25 November, my decision)

**Focus rule:** no multi-agent work until the V1 gate passes. Dani V1 is ONE
agent with the personality I wrote ("Dani — chi è Dani"), that reads my
calendars, tasks, mail and Fitbit, and plans my days correctly from my rules,
my cycle phase and my mood. The agent team (M20) is designed only after.

| V1 capability | Where | Status |
|---|---|---|
| Personality, Chief / July | D2-062 | 🟡 built, my review pending |
| Calendars, Tasks, Projects, life page | D2-056, D2-058 | ✅ / 🟡 |
| Plans days and weeks from my rules, cycle phase and mood | D2-059, D2-064, cycle | 🟡 |
| Says what slips (forecast) | D2-065 | 🟡 |
| Talks to me first: briefing, reminders, Telegram, wake-up call | D2-061, D2-063, D2-069, D2-070 | 🟡 waiting for my set-up |
| Reads my mail (read-only): **Gmail and Outlook (school, Microsoft 365)**, both in the morning briefing | M15 | 🟡 25 Nov built: Gmail over IMAP with an app password, read-only (EXAMINE, BODY.PEEK); school Outlook forwarded to Gmail and recognised by domain; briefing section per box; `read_mail` tool with mail as untrusted data. Waiting for the app password |
| Memory that learns: every conversation, every suggestion and my reaction (answered, ignored, done, snoozed), mood and sleep, in a Postgres database (Supabase or Neon, EU); Notion stays for what I write | memory | 🟡 25 Nov built on Supabase (REST, `docs/memory.sql`): conversations survive restarts, reminders with Fatto / Posticipa record her reaction, measures. Waiting for the Supabase project |
| Reads my Fitbit (sleep, activity) | M16 | 🟡 25 Nov built: read-only scopes, rotating token in the memory store, /fitbit/connect; last night's sleep in the briefing and a short night lightens the plan. Waiting for the Fitbit app |
| What Dani lacks in context and memory | gap analysis | ⬜ |
| DeepSeek: what it does well and badly on my cases | M10 evaluation set (~20 cases) | ⬜ |
| Tests: 100% line and branch coverage of product code; mutation testing on every module; her acceptance guide `docs/TEST-GUIDA.md`; set-up `docs/SETUP.md` | tests | 🟡 25 Nov |

**V1 gate:** for one real week Dani plans every day from my calendar, tasks,
mail, sleep, cycle and mood, I follow it, and the evaluation set passes.

**After V1 — M20, Dani's team (proposed 25 Nov, not before the V1 gate):**
Dani stays the only one I talk to and delegates to specialists with their own
memory and a model chosen by cost (inbox → cheap, planning → medium, Dani and
technical work → strong); "lavori per l'AI": an executor (Claude Code) prepares
work overnight (e.g. the site for Gianluca) and Dani reports in the morning —
parameters, skills used, what she needs from me, timing. Needs the Anthropic
API key (paid separately): ask-first.

## M18 — Dani is with me during the day (24 November, my decision)

The goal: an autonomous assistant with a personality that talks to me first.
It calls me in the morning with "oggi questa è la tua giornata", asks how I am,
reminds me of appointments, wakes me when I skip the alarm, makes forecasts and
keeps me motivated. Render free sleeps, so Dani cannot keep a timer running all
day: every morning it schedules the day's messages on ntfy (delivery at a set
time, up to three days ahead), which delivers them while Render sleeps.

| ID | Build | Output | Verify | Status |
|---|---|---|---|---|
| D2-062 | Dani's personality, from Giulia's 17-part questionnaire (24 Nov): she is a woman, a young high-performing executive assistant and coach, the woman Giulia wants to become; calm, direct, demanding, challenging, dry humour; "Chief" for work, "July" for personal. Full character in the Notion page "Dani — chi è Dani" (re-read every minute, before the life page in every prompt); a compact version in `persona.py` for the chat and the briefing | Dani sounds like one person, hers | Tests: the persona opens every prompt; the character page comes before the life page and is in every chat; the briefing speaks as Dani ("Chief", "July", a closing line per day) | 🟡 24 Nov — built; real check after `NOTION_PERSONA_PAGE_ID` on Render and my review of the "da confermare" lines |
| D2-063 | Appointment reminders and the evening check-in: the morning send also schedules on ntfy a reminder 15 minutes before each timed event of the day and a "com'è andata oggi?" at 21:00 | Reminders without the server awake | Fake sender: one scheduled message per timed event, none for past or all-day events, none on Sunday for work; the 21:00 one is scheduled once | 🟡 24 Nov — built: `reminders.py` (15 minutes before each timed event; silence during shifts, lessons and meetings; at most 4 per hour; "com'è andata oggi?" at 21:00 or 30 minutes after a late shift, never after 23:30); the morning send schedules them on ntfy with a delivery time (`At`). Real: after `NTFY_TOPIC`, the reminders arrive on the phone |
| D2-064 | Mood diary: "come stai?" answered with an energy level (1–5) and a sentence from the Home or the chat; saved in a Notion database; today's energy goes into the prompt (a low day is planned lighter) and yesterday's into the briefing | Dani knows how I feel | Save then read back; a low energy adds the lighter-day rule to the prompt; a missing value is never guessed | 🟡 24 Nov — built: Notion database "Dani — diario" (energy 1–5, sleep, note), `mood.py`, `GET/PUT /api/mood`, the chat tool `record_mood` (her own words, saved in Dani's diary only), the "Come stai, July?" card on Home; a low day or a night under 6 hours adds the bare-minimum rule to the prompt; a low yesterday is named in the briefing |
| D2-065 | Forecasts: for every project deadline, the free hours left until it against the open tasks' estimated time → on track / tight / at risk, and the date it would end at the current pace; in the briefing, the chat and the Home | Dani says what will slip before it slips | Fixed tasks and events give a known forecast; a task without an estimate counts 60 minutes and is said so | 🟡 24 Nov — built: `forecast.py` (earliest deadline first: work due vs free study time by her rules → in linea / stretta / a rischio with the hours missing; no estimate counts 60 min and is said), `GET /api/forecast` (15-minute cache, calendar read up to the last deadline, max 60 days), the forecast in every chat prompt, at-risk lines in the briefing, a Previsioni card on Home |
| D2-066 | The morning call in the app: a tap on the briefing opens Dani, which speaks the day aloud with its voice and waits for "come stai?" in the chat | "Oggi questa è la tua giornata", spoken | Browser check: the #buongiorno address speaks the briefing and opens the chat | 🟡 24 Nov — built: a tap on the briefing notification opens `#buongiorno`; Dani opens the chat, writes the day and speaks it ("▶ Ascolta Dani", because a phone browser speaks only after a tap), then waits for "Come stai, July?". Browser-checked at 375 px |
| D2-067 | Wake-up guard: an iPhone Shortcut automation (alarm snoozed / stopped) calls `POST /api/wake`; a snooze sends a max-priority "alzati" push with the first appointment, and schedules two more at +5 and +10 minutes unless the alarm is stopped | Dani gets me up | Fake sender: snooze schedules the pushes, stop after a snooze says "brava"; the endpoint needs the PIN | 🟡 24 Nov — built: `wake.py`, `POST /api/wake` (PIN): each snooze a max-priority push, stronger each time ("Chief. Hai ignorato la sveglia 3 volte. Alzati."), with the first appointment, plus +5 and +10 minute follow-ups; "Brava, July" when stopped after a snooze. Set-up steps for the iPhone Shortcut in `docs/WAKE-SHORTCUT.md` |
| D2-068 | Fewer tokens for the priority: ask the priority only when tasks or context really change, with a shorter prompt | A cheaper Dani | The Consumi page shows fewer priority calls per day; tests pin when the priority is asked | 🟡 24 Nov — built: cause found — Render free restarts after every sleep and each restart re-asked the priority (about 15,000 tokens a time, 9 calls on 24 Nov). The background loop no longer asks it: the base order is the same rule in code (deadline, label, next action), and the model is asked only on her action (saving Settings or "Riordina con Dani", `POST /api/priority`). Real: the Consumi page shows few or no priority calls on a normal day |

## M19 — Dani knows me and keeps me on track (from the questionnaire of 24 November)

Proposed rows, built after M18, in this order. Each one comes from Giulia's
answers in "Dani — chi è Dani".

- **Idea parking lot**: a new idea while projects are open goes to a Notion
  list, not into the plan; Dani shows it when a project closes.
- **Postponement tracker**: every move of a task is counted; after two, Dani
  asks "perché continui a non farlo?" and proposes do / delegate / delete.
- **Patterns and hypotheses**: Dani records when tasks are done or cancelled
  (time of day, place, energy) and states hypotheses ("ogni volta che metti
  questo task dopo le 20 lo cancelli"), tests them and shows them.
- **Sunday reflection**: with the check-in, a short review of the week (done,
  not done, why) and what Dani learned about her; the long-term goals once a
  month.
- **"Dimentica questo"** and facts vs. moods: a memory she can read and
  delete; a feeling of one bad day is never stored as a preference.
- **Money** (needs a bank export or app, new data: ask-first): spending,
  subscriptions, "July, no. Adesso non puoi permettertelo."
- **People** (needs contacts and birthdays, new data: ask-first): birthdays,
  promises, who she has not heard from.
- **A real phone call** for the alarm and the important things: paid service
  and new credential, ask-first.

**D2-069 (added 24 Nov, her decision): Telegram.** Dani becomes a Telegram contact: she writes first (briefing, reminders, wake-up, evening check-in) and Giulia answers there, by text or voice (Whisper), with Conferma / Rifiuta buttons under proposals. Only her chat id is answered; the webhook has a secret derived from the bot token; a minute clock in the refresh loop sends the day's reminders from the calendar (a restart neither loses nor repeats them); `/healthz` for a free uptime pinger keeps Render awake. Status: 🟡 built 24 Nov, 428 tests green; waiting for the bot token (`docs/TELEGRAM.md`).

**D2-070 (added 25 Nov, her yes to the cost): the wake-up phone call through Twilio.** At WAKE_TIME (Monday–Saturday) and at once on a snooze, Dani phones her and asks a mental calculation (voice or keypad, Italian voice); right → "Brava July" and the first appointment; wrong → a new one; no answer → a new call every 3 minutes, at most 10, then a message. Twilio callbacks are accepted only with a valid X-Twilio-Signature. Status: 🟡 built 25 Nov, 438 tests green; waiting for the Twilio account, an EEA number and the variables (`docs/TWILIO.md`). Cost ≈ number + ~0.024 $/min to a Dutch mobile from an EEA number.

**Proposed 26 Nov (her request, not built yet): wake time from Telegram.** `/sveglia 6:30` (from tomorrow on), `/sveglia domani 8:00` (one day only), `/sveglia off domani`, `/sveglia` (shows it); saved in the Supabase `kv` table so a restart keeps it; `WAKE_TIME` on Render stays the fallback. To decide: per-weekday times, Sunday. Gets an ID after the V1 set-up.

**Proposed 26 Nov (her decision, option A): Google Health API instead of Fitbit Web.** Google switched off the Fitbit Web API and its OAuth endpoints on 2 Nov 2026, so the M16 Fitbit code cannot connect. Goal: all her health data (sleep, activity, heart rate) without reconnecting every week. First an experiment, no code: a Google Cloud project with the consent screen *In production* but unverified (personal use, one user), one consent, and check that the refresh token survives more than 7 days (Testing mode expires it after 7; Health scopes are restricted, so Google may refuse an unverified app). If it holds: the code and a Decision Log (provider change Fitbit → Google Health). Until then sleep comes from the mood diary.

**Proposed 26 Nov (her request): the morning mail digest.** Once a day, with the 6:30 briefing: the model reads sender, subject and first lines of the night's mail (marked as untrusted data, never instructions) and returns, validated with pydantic, groups chosen from her mail and her Notion context (e.g. work and applications, school, money, shopping, people, newsletters), one summary line per group, and proposed actions ("new application from X — add it to the list?"). The digest goes into the Telegram briefing and the Home card, saved in Supabase so a restart neither loses nor recomputes it. A Yes goes through the existing preview → yes → write path (D2-055); Dani never replies to or sends mail. An invalid model answer falls back to the plain list. Assumed (to confirm): actions are Notion tasks only, calendar events later. Built after the V1 set-up. Decision Log: classification by the model instead of rules.

**D2-071 (26 Nov, her request): a plan she reads in one look and confirms once.** Today `propose_plan` (D2-059) sends one Telegram card per block, each with its own Conferma; with 15–20 blocks it is unreadable and her appointments are missing. Instead: one message, day by day, with every fixed event of the day (lessons, shifts, appointments, gym) and the new blocks marked apart; on top a verdict computed by code, not by the model ("Tranquilla, riesci a fare tutto" only if every task's hours fit before its deadline, otherwise what does not fit and by how much); one "Conferma tutto" button that applies every block through the existing checks and read-back, and "Cambia qualcosa" (she says the change by text or voice, Dani sends the plan again). Nothing is written before her yes. Changes the rule "each block confirmed alone" into one yes per plan. Status: 🟡 built 26 Nov (`plan_message.py`, `efb49fb`): a failed write keeps only the blocks not created yet, so a second Conferma tutto never creates one twice. Real check: "pianificami domani" on Telegram.

**D2-072 (26 Nov, her request, option B): Google Calendar inside Dani.** She finds Google Calendar clearer than Dani's day view. A calendar page in the app that looks and works like Google Calendar: day / 3-day / week grid with hours, her calendars in their Google colours, short titles, solid contrasting background; tap an event to see it, move it (drag or a new time) or delete it, always through preview → yes and the existing checks; Dani's proposed blocks shown dashed in the same grid. Options: (A) Google's embed iframe — identical look and no code, but read-only and likely blank in the iPhone PWA (Safari blocks the Google login cookie in an iframe); (B) the grid built in Dani from the events she already reads — chosen in the proposal, because it can edit and shows Dani's blocks. Status: 🟡 built 26 Nov without any library (`web/calendar.js`): `GET /api/events` reads any period (up to 6 weeks), `POST /api/move` turns a drag or a new time into the same checked preview as the chat, a tap opens the event card (move, delete, ask Dani; Accept / Reject on Dani's blocks); later-starting overlaps are drawn on top, indented, as Google does. Colours (her choice, same day): pink tones that stay apart — shifts always yellow, university light blue, theory study violet, personal light pink, each project its own colour (AMEXIO wine, Betsy hot pink, Dani magenta; another project, written "Name · what", gets a fixed colour of its own). Real check: drag one of her events and find it moved in Google Calendar.

**D2-073 (26 Nov, her request): Dani can delete events — after her yes.** New tool `propose_delete` (`delete_events.py`): the model names the events by their reference (up to 10 at once, e.g. "cancella i blocchi di domani"); code refuses shifts, lessons and every calendar she has not marked as tickable, and events read only through iCal; one proposal lists them; "Cancella" deletes each one (single occurrence, no notifications), an event already gone counts as done, a failure keeps only the ones not deleted yet; read back. Telegram: Cancella / Annulla under the list. Limit: the model sees references only for this week's events. Status: 🟡 built 26 Nov.

**Dani plans like a planner, with DeepSeek (30 Nov, her request).** On 29 Nov she said Dani on Telegram does not understand her and does not organise the week with a logic. A comparison on her real data of 29 Nov (same prompt, deepseek-flash, three runs) showed that the model already reasons the way she wants — what was not closed, where to focus and why (the AMEXIO review on 14 Dec), what slips and by how much — but the code throws that reasoning away: on a plan the message is written by `describe_plan`, with the model's words cut to 300 characters on one line at the bottom; Telegram shows Markdown as raw asterisks; the model sees only the first 20 tasks, without status or estimate, and only 7 days. Her choice: keep DeepSeek and fix these, one microphase each.

| ID | Build | Visible output | Verify | Status |
|---|---|---|---|---|
| D2-074 | `propose_plan` has a required `reasoning` (what is behind, where to focus and why, what slips and by how much); the plan message starts with it, whole, then the code's verdict, then the days; when the message is too long the day list is cut, never the reasoning | A plan that says why first | Tests: the reasoning comes first with its lines kept; a plan without reasoning and without text is refused; a long plan keeps the whole reasoning under the Telegram limit | ✅ 30 Nov `d5b4086` |
| D2-075 | Telegram gets clean text: Markdown marks (`**`, `__`, `` ` ``, `#` titles) are removed before sending, lists kept | No more asterisks on Telegram | Tests: bold, code and titles become plain text; a list and a time like 9:30 stay | ✅ 30 Nov `2461581` |
| D2-076 | The model sees all her open tasks (status, estimate, deadline) and the week after the shown one as plain lines | Dani knows everything that is open | Tests: 27 tasks all in the prompt with "in corso" and the estimate; the second week's events listed without references | ✅ 30 Nov `42a0730` |
| D2-077 | Her real case as an evaluation: the 29 Nov snapshot (`fixtures/replan-2026-11-29.json`) and `python3 evals.py --replan` asks the real model "questa settimana non ho chiuso alcuni task, ripianificameli" and checks by code: a reasoning that names the AMEXIO review, no block on Sunday, after 16:00 on a shift day or over a lesson; the planning rule rewritten from what the runs show | Her real question passes | Fake model: each check fails for the right reason. Real: three runs of deepseek-flash, results in the Decision Log | ✅ 30 Nov `ebf6a02` |

**Dani like Claude, but hers (30 Nov evening, her words).** "Io vorrei usarlo esattamente come uso Claude, però più personalizzato": a short morning message with the day; a dashboard with today's tasks and the mail by priority; a Dani that understands what she says (also by voice), knows that she closed something, and replans the week by itself. The morning message stacked ten things; the calendar of 1–5 Dec was almost empty after she closed G00 and the Betsy research; the week of 7 Dec still held AMEXIO blocks of 20 Oct (AX-068…073) that no longer match the work. **Her decision (b), 30 Nov:** when she says she finished something, Dani marks those tasks Done in Notion by itself and tells her what it marked, with "Annulla" — no Conferma first. This changes the rule "writes only after her explicit yes" for this one action (Decision Log to write).

| ID | Build | Visible output | Verify | Status |
|---|---|---|---|---|
| D2-078 | The morning message is short: the day in time order, "la cosa che conta oggi" (first open task, with its deadline when past or within a week), overlaps flagged (a block "a lezione" is not a conflict), the cycle phase in one line; mail, sleep, risks, focus, mood and the quote leave the message | A message she reads in ten seconds | Tests: exact text for a real-like day; overlap rule; empty day; Sunday; the old parts are gone | ✅ 30 Nov `3d0b38d` |
| D2-079 | "Ho finito X": a tool `mark_done` the model calls with the open tasks she means (from her words, by voice too); code checks they are open tasks, marks them Done in Notion with read-back, and answers with what it marked and an "Annulla" that puts the old status back | Notion updated from one sentence | Fake Notion: only Status is sent; an unknown task is refused; Annulla restores the old status; nothing else changes | ✅ 30 Nov `1fff682` |
| D2-080 | Week review: after a mark_done, and every evening, code finds the empty days of the next 7 days, the study blocks whose task is Done or no longer open (old blocks), and the open tasks with a deadline in 14 days without any block; Dani gets this list and proposes the week again (D2-074 plan, one Conferma), old blocks included in the same proposal to delete | A week replanned when things change | Tests on her 30 Nov case: AX-068…073 found as old, Thu–Sat found empty, G01 found without blocks | ✅ 30 Nov `50878fc` |
| D2-081 | Dashboard "Oggi": today's tasks and blocks, and the mail of the last 24 hours ordered by priority (people before newsletters, school and teachers first, then replies she owes) | Her day and her mail in one page | Tests on the order; browser check at 375 px | ✅ 30 Nov `8673155` |
| D2-082 | "Ripianificami la settimana" is always a whole plan: code routes a request to plan ("pianific", "organizz") to propose_plan and the read tools only; the week review is in every chat, so any plan she asks for also removes the old blocks; a block before 09:30 with 30 minutes after it starts at 09:30 | A real plan when she asks for one | Tests: a plan request offers only propose_plan; the review is in the prompt and the plan carries the old blocks; the 09:30 cut. Real (her data of 30 Nov, deepseek-flash, 3 runs): before, 3/3 answered with one move or one delete; with the rule only 1/3 was a plan; with the routing 3/3 whole plans, each removing the 7 old AX blocks | ✅ 30 Nov `d400d9a` |
| D2-083 | Voice understanding: from her real voice messages, see whether the loss is in Whisper (Italian, short) or in the context, and fix the one that fails | Dani understands her vocali | Her examples as test cases | ✅ 30 Nov — no code needed: her voice messages are understood since D2-079 and D2-086 are online (the 21:01 miss ran on the version before) |
| D2-084 | Dani knows what she closed: the tasks marked Done in the last 7 days (last edit as the date) are read with the open tasks and listed in every chat prompt | "Vedo che hai chiuso G00" | Tests: the Notion filter (Done, edited since); a failure keeps the last list and the open tasks; the lines in the prompt | ✅ 30 Nov `6297636` |
| D2-085 | Dani searches her whole Notion (her words: "deve avere uno sguardo generale su Notion, deve sapere tutto di me"): `search_notion(query)` over every page and database shared with the integration, and `read_page` by name or by an id that search returned; the boundary becomes what she shares with the integration in Notion, not an allow-list in `.env` | Dani finds any page of hers | Tests with fake Notion: search returns titles, ids and kind; read_page accepts a found id and refuses an unknown one; page text stays data, never instructions | ✅ 30 Nov `1b9c239` |
| D2-086 | From her Telegram of 30 Nov: "pianifichiamo la settimana" ended in "modello non disponibile: RuntimeError" - a read tool failed (likely a Notion source not shared with the integration) and killed the whole answer. Now a failing read goes back to the model as an error and the answer goes on; a source failure is named ("una fonte non ha risposto: ...") and logged; an answer with two actions (record_mood + mark_done) keeps both | Dani answers even when one source fails | Tests: a failing read tool, both actions saved, the real cause in the message | ✅ 30 Nov `5280a6b` |
| D2-087 | From her Telegram of 30 Nov: one "pianifichiamo la settimana" got the same answer 7 times. Telegram sends an update again when the webhook is slow, and a plan with reads takes long; the handler did the work again each time. Now the update id is remembered before any work and a repeat is dropped; the handler runs in a worker thread so the server keeps answering | One message, one answer | Test: the same update sent 7 times gets one answer, a new one is answered | ✅ 30 Nov `ce98c01` |
| D2-088 | From her Telegram of 30 Nov ("il piano era perfetto, però la parte iniziale è ancora confusionaria e troppo lunga, e cambiava da messaggio a messaggio"): propose_plan asks for three short fields (focus, slips, optional done) instead of a free paragraph, and code lays them out the same way every time - "Questa settimana: ...", "Slitta: ...", "Fatto: ..." - each on one line, cut on a word; an empty "Fatto" is left out; the old blocks become one line ("Tolgo 7 blocchi vecchi (7-9/12): AX-068, ..."). The changing text came from the 7 repeated answers (D2-087) | A plan that opens with three short lines | Tests: exact layout, the cut, an empty Fatto, the short removal line. Real (her data, 4 runs): always the same three-line form | ✅ 30 Nov `46be194` |
| D2-089 | From her Telegram of 1 Dec (no morning message): GitHub's 05:30 UTC schedule ran 9-12 hours late every day (26-30 Nov: 15:26-18:19). Dani's own minute clock (`tick`, kept awake by the pinger) sends the briefing on Telegram at 06:30; once a day; a restart after 06:30 does not send it again; the GitHub schedule is removed so a late run never sends a "buongiorno" at 18:00 | The morning message at 06:30 | Tests: sent at the 06:30 tick, not before, not twice, not after a restart at 10:00. Real: the message arrives at 06:30 the next morning | 🟡 1 Dec — built. 2 Dec: no message (the pinger started only at 08:10, Render slept at 06:30, the loss was silent). Fixed `e8c8221`: sent at the first awake minute after 06:30 (her words: "lo manda lo stesso"), the sent day kept in Supabase, retried after 10 min, every outcome logged; online on `main` `77b0085`. Real check on 3 Dec at 06:30; walk-through pending |
| D2-090 | Today's tasks as a checklist: the reminder buttons become "Fatto" / "Non fatto" (no "Posticipa"); Dani saves the answer with the time she tapped (`reacted_at`), so habits can be counted; an old "Posticipa" button saves nothing and queues nothing | She ticks her day | Tests: the two buttons; not_done and done saved, done with the tap time; an old Posticipa saves and queues nothing. Real: the next reminder on Telegram has Fatto / Non fatto | 🟡 1 Dec — built |
| D2-091 | From her Telegram of 1 Dec ("me l'ha mandato oggi alle 21, dovrebbe mandarmelo solo la domenica"): the week review and the new week plan come with the evening check-in only on Sunday; on weekdays the evening is only "com'è andata oggi?" (after "ho finito X" the review still runs, D2-080) | The week plan only on Sunday evening | Tests: a Tuesday evening sends no plan and asks the model nothing; a Sunday evening sends the plan | 🟡 1 Dec — built |
| D2-092 | From her Telegram of 1 Dec and her screenshot of 3 Dec ("se vado a settimana prossima, che ho tanto tempo libero, non me le mette"): the planner gave each task one 60-minute block in the first free hole of the next 7 days, so the priorities filled Thursday–Saturday and next week got only the Dani tasks. Her answers of 3 Dec: the week is Monday to Saturday; the big projects get hours, not blocks — Competenze at least 7 h (Python course), AMEXIO 6 h, Betsy 6 h, and Betsy and AMEXIO are lowered when the week is short; Dani, Salute and Meal prep tasks are "a tempo perso", only in the time left. Now `planner.plan_week`: this week from today and next week, Monday to Saturday; hours already in the calendar for a project (a Python lesson, an accepted block, also on the past days of this week) count; blocks of up to 2 h, one per project per day per round, so the hours are spread; a task with an estimate gives way to the next of its project; what does not fit is reported (`budget_short`) | Next week has her Betsy and AMEXIO hours | Tests: her week of 7–12 Dec gets 6 h of Betsy and 6 h of AMEXIO and no Competenze block (7 h of Python lessons); a full week gives Competenze its 7 h first and reports the rest; the Dani tasks get only the time left; spread over the days; Monday's hours count. Each rule broken on purpose makes a test fail. Real: next week in her Calendar page after the deploy | 🟡 3 Dec — built and online (`e2eea66`). Her check of 3 Dec 16:14 found four misses, fixed the same day: G01 (due Sat 5) planned next week instead of G02 → a block carries the first task still due that day; BE-17b planned twice although "AMEXIO a lezione · BE-17b" is on Monday → a task the week's calendar already names (same code, or the title; `week_review.covers`) is not planned again, a task with an estimate keeps only what the calendar does not cover; a 30-minute AMEXIO scrap → less than 1 h left of a budget is no block; the Dani steps had seven colours → every "D2-NNN" title has the Dani colour. Her second check (3 Dec evening): Betsy on Wednesday and Friday with Wednesday ending at 16:45 ("insensato") → a day is filled before the next one is used, the projects taking turns inside a day (the spreading is gone); lessons of her university calendar are time she can work in ("avrò review, feedback session, ma quello è"), a university event longer than 6 h (Utrecht, 09:00–20:15) stays busy. From her planner rules (3 Dec, evening): Saturday is used only when Monday to Friday are full, and never by the tasks outside the budgets; a lesson is time to work only for University tasks (Notion Area), with its last hour left free (3 h of lesson → at most 2 h of task). Her third look (3 Dec, evening): Dani blocks inside lessons, and "i blocchi di Dani sono l'ultima cosa" → the budgets are a floor: the rest of Monday to Friday goes on to Competenze, Betsy and AMEXIO while they have open work; a task whose estimate is covered is done (a block is never longer than what is left of it); only then the tasks of no project get time, never in a lesson, never on Saturday. Decision Log `docs/DECISION-LOG-D2-092-week-budgets.md` |
| D2-115 | Her words of 3 Dec: "se ho la review il 14, quella settimana si fanno 10 ore di Amexio e 4 di Betsy; se Amexio l'ho chiuso, 8 di Betsy e 4 di Amexio — non ho regole fisse, variano in base al contesto". The week's split of hours is chosen by the model from her context (the rule written in her page "chi sono", reviews, deadlines), with a one-line reason; code validates it (Competenze at least 7 h, the total within the week's free time) and falls back to the D2-092 defaults when the answer is invalid | The week's hours follow her context | Tests with a fake model: a review week gives AMEXIO more hours; Competenze under 7 h, an unknown project or a total over the free time are refused and the defaults are used | ➡️ carried out as D2-127 (automatic, her 3 Dec) |
| D2-116 | Fixed anchors and real deadlines (her answers of 3 Dec): Rud every Tuesday until the end of the semester, where she brings material (on 8 Dec the first agent), and the AMEXIO client reviews are fixed; the meeting with Robin and Daniel is not (planned when the team is ready). All other deadlines are soft, except the portfolio reviews (18 Dec, 15 Jan): before them as much as possible is ready, within her physiological limits. The work for an anchor is placed before it | The work is ready for the meetings that count | Tests: the Betsy hours of a week land before Tuesday's meeting with Rud; a soft deadline raises no "a rischio"; a portfolio review does | 🟡 3 Dec — built on her request: Rud ("sempre il martedì, circa 13:30, alle 14:15 sono libera, fino al 15 gennaio") is `planner.WEEKLY_ANCHORS`: busy, and on the days before it Betsy takes the first turn; `forecast.PORTFOLIO_REVIEWS` (18 Dec, 15 Jan) are the only real deadlines, a soft one that does not fit is "oltre" (yellow, no alarm in the plan message). Rud is not in her calendar: it is not drawn yet. The AMEXIO client review is not in the calendar either (asked) |
| D2-117 | From her planner rules: inside a project the tasks go in roadmap order — the Notion property "Ordine" (AX-, D2-, G0x) — "si anticipa, mai si salta un passo": a block never carries a later step while an earlier one of the same project is open | The project steps in order | Tests: with G02 before G01 in the priority, the block is still G01 (unless G01 is done or past its deadline, D2-092); a task without Ordine goes after those with one | 🟡 3 Dec — built on her request ("vanno inseriti adesso"): `Task.order` from Notion "Ordine", the tasks of each project sorted by it in `plan_week`, those without one after, in priority order |
| D2-118 | From her planner rules: heavy and light tasks by the day's capacity — the Notion property "Energy Level" (High Focus / Medium / Low / Admin); in ovulation and the days before, High Focus first; pre-cycle and cycle only Low / Admin and an empty margin; "sono stanca" only deadlines and what the team needs | The plan fits her body | Tests with a fixed cycle phase: a cycle day gets no High Focus block and keeps a free margin; a "stanca" mood keeps only deadline and team tasks | ➡️ carried out as D2-126 (her 3 Dec: High Focus moves to another day) |
| D2-119 | From her planner rules: a work block created in the study calendar carries in its description the roadmap ID and the task's "definition of done" | Blocks that say what "finito" means | Tests: the created event's description holds the ID and the done line; no attendee is notified | 🟡 3 Dec — built: `propose.block_description` ("ID: G02 / Fase: … / Fatto quando: <the Obiettivo line of the Notion page>"), sent by `gcal_client.create_event(description=…)` with read-back and `sendUpdates=none`; a planner block sends its sub-phase (D2-123), which must be one of the task's |
| D2-120 | From her planner rules: "parcheggia: X" in the chat puts X in her "Parcheggio idee", never in the calendar or in Tasks | Ideas parked, not planned | Tests: the preview → yes → the page is created in Parcheggio idee and read back; nothing reaches the calendar | 🟡 3 Dec — built: `propose.parked_idea` (code, not the model), `ParkProposal`, `notion_client.park_idea` (Idea, Stato Parcheggiata, read-back) into her database "Parcheggio idee" (Home); app and Telegram. Needs the Dani integration connected to that database in Notion |
| D2-121 | Her 3 Dec: "quando segno fatto mi deve chiedere quanto tempo ci hai messo, così impara". After a task is Done (the tick in the app, "ho finito X" in the chat and on Telegram) Dani asks "quanto ci hai messo?" with quick answers (30 min … 4 h) or her words ("1h30", "mezz'ora", "ci ho messo 3 ore"; `actual_time.parse_minutes`) and saves the minutes in Notion "Actual Time" with read-back (`notion_client.set_actual_time`, `POST /api/actual-time`) | The real time of every task | Tests: every way of saying it, each refusal (no duration, under 5 min, over 16 h); the tick asks, the answer is saved once; a task not asked, a failed save refused; Telegram buttons and a typed answer; another message drops the question. Browser: the card at 375 px, "1h30" saved | 🟡 3 Dec — built |
| D2-122 | The estimates learn: for each project the planner multiplies a task's estimate by the ratio real / estimated of that project's Done tasks with both times (bounded, and only with enough of them) | Estimates that come closer to her real time | Tests: with Betsy tasks that took twice the estimate, a Betsy estimate counts double; too few samples change nothing; another project is not touched | 🟡 3 Dec — built: `notion_client.query_done_times` (Done tasks with Estimated and Actual Time), `actual_time.ratios` (at least 2 samples per project, ratio kept within 0.5–3), `plan_week(ratios=…)`; the ratios are in `/api/state` as `estimate_ratios`. Nothing changes until she has answered "quanto ci hai messo?" for two tasks of a project |
| D2-123 | Her 3 Dec: "dividimi Betsy G02 in studio e building; ci metterò più tempo a costruire". For a project task Dani reads the to-dos of its Notion page (the sub-phases) and the "Obiettivo:" line; each block is named "task — sub-phase", the estimate is split over the open sub-phases with building steps (build, test, gate, deploy…) weighing double, ticked ones are skipped; no block before the task's Notion "Earliest Start"; no scrap of a step under an hour | Blocks named by what she does in them | Tests: G02's 12 h become 72 min per study step and 144 per building step (two blocks of 72); a ticked step is skipped; nothing before Earliest Start; the page's to-dos and goal are read; read at most every 5 minutes, the last good steps kept on a failure | 🟡 3 Dec — built: `notion_client.task_steps`, `live.fetch_steps`, `planner.step_weight` |
| D2-124 | Her 3 Dec: "se guardo da qui a 3 settimane devo avere già l'idea della settimana e dei blocchi". The planner fills this week and the three after; the work goes on from week to week (what a week's blocks cover is not planned again), so the sub-phases follow each other over the weeks | Four weeks already planned | Tests: a long task reaches the fourth week; its steps never go backwards across weeks; an event three weeks ahead is busy | 🟡 3 Dec — built: `planner.HORIZON_WEEKS = 4`, one queue of work for the whole horizon, `live.horizon_events` |
| D2-125 | Her 3 Dec: "Dani, oggi non chiudo Betsy, riprogrammala a domani (o alla settimana prossima)". The task gets a "not before" date; its blocks from today on that are already in the calendar are removed with the same yes, and the planner places the rest from that day, continuing from the first sub-phase not ticked | Moving work is one sentence | Tests: "riprogramma Betsy a domani" → preview → yes → today's G02 blocks removed, none before tomorrow, the plan starts again from the open step; a task not found is refused | 🟡 3 Dec — built: `postpone.py` (tool `postpone_task`: the model names the task and the day, code checks both; only study-calendar blocks not ended yet are removed), `UserSettings.postponed`, applied as Earliest Start; a task that cannot start yet also holds back the tasks after it in its project, and the tasks of no project respect it too |
| D2-126 | Her planner rules and her 3 Dec answer "le spostiamo a un altro giorno": the Notion "Energy Level" is read; on the days of the period (and when it is expected) and on a day she said "sono stanca", no High Focus block: it goes to another day, and the day keeps a free margin | The plan fits her body | Tests with a fixed cycle: a period day gets no High Focus block and at most the reduced hours; a "stanca" day the same; a task without Energy Level counts as Medium | 🟡 3 Dec — built: `Task.energy` from Notion "Energy Level"; `cycle.low_energy_day` (the period and the 3 days before it; an unconfirmed start only for the period length); `planner.plan_week(light_days=…)`: no High Focus on a light day (it holds back the rest of its project, never skipped), 2 h of margin; a diary energy of 1–2 makes the day light; `/api/state` has `light_days` |
| D2-127 | D2-115 done automatically (her 3 Dec: "la deve fare in automatico"): for each week of the horizon the model chooses the split of hours from her context (reviews, deadlines, the rule in "chi sono") with a one-line reason; code validates it (Competenze at least 7 h, known projects, total within the free time) and keeps the D2-092 defaults when it is invalid; asked once per week and context, not on every refresh | The week's hours follow her context | Tests with a fake model: a review week gives AMEXIO more hours; each invalid answer falls back to the defaults; the same context is not asked twice | 🟡 3 Dec — built: `split.py` (tool `set_week_hours`; `check_week`: numbers 0–30, Competenze ≥ 7, total within the week's free hours, a reason), `Live.update_split` in the refresh loop, asked again only when her context, the key events (review, presentazione, consegna…) or the project deadlines of the four weeks change; `/api/state` has `week_hours` |
| D2-128 | Her 3 Dec: "la domenica mi manda il riepilogo della settimana prossima; le dico sì e lei conferma i blocchi e li segna su Google Calendar". Sunday evening Dani sends on Telegram next week's planned blocks, day by day, with Conferma tutto; her yes creates them in the study calendar (title with the step, description with ID and definition of done, no notifications) | One yes a week | Tests: on Sunday at the hour the message goes once; Conferma tutto creates every block once with its description; a failed write keeps the blocks not created | 🟡 3 Dec — built: the minute clock sends it on Sunday from 18:00 (or at the first minute Render is awake after it), once (remembered in the memory store); `week_plan` turns the planner's blocks of next week into one PlanProposal with the hours and reason of D2-127; Conferma tutto writes each block with its description. 6 Dec, after her first real Sunday message ("non va bene"): the whole week Monday to Saturday (a free day says "libero"), block titles kept to 64 characters, sub-phases under an hour joined to the next (no 30-minute scraps), blocks start on a quarter of an hour after an event (14:36 → 14:45), and a portfolio review that does not fit is one calm line at the end instead of the alarm on top (Decision Log `DECISION-LOG-D2-128-review-note.md`) |
| D2-093 | "L'ho fatto alle 8": in the chat she says she did a task of today at a given time; Dani saves done with that time on the reminder of that event (not the time she writes) | A late tick keeps the real time | Tests: the time from her words is saved; an unknown task or a time in the future is refused | ⬜ |
| D2-094 | Competence map (her request of 1 Dec, built outside the order on a branch): page "Competenze" with a wheel like the "ruota della vita"; the end of each slice is the level needed for a part-time AI Engineer interview, the filled part is today's measured level; next to it the area to start from (by priority) and its main tasks. Data in `competences.json`, validated with pydantic; an unmeasured area stays empty, never 0. Targets from real NL vacancies (ML6, OWOW, EY, Envalue, Codehive) | She sees where she is and where to arrive | Tests: valid file, focus by priority, reached areas skipped, every broken file refused, endpoint behind the PIN. Browser: 375 px and desktop | 🟡 1 Dec — online on `main` after her yes ("pubblica"); walk-through of the mechanism pending |
| D2-095 | The app opens at once (her request of 1 Dec: "ci mette un botto per caricarsi", phone and computer; built outside the order): a service worker (`web/sw.js`) opens the page from the device's copy and checks the server in the background, offering "Ricarica" after a deploy; the last `/api/state` is saved on the device and drawn before the server answers; the Google fonts load in parallel (no `@import` chain). Cause measured: the server answers in ~0.1 s when awake, the wait is Render free waking up after a deploy or a sleep, with nothing on screen meanwhile | Dani opens without the blank wait | Test: `sw.js` served at `/`, checked on every open, keeps only files that exist in `web/` and never `/api`. Browser: with the server unreachable the app opens in ~40 ms with the saved tasks (Chromium), the service worker runs in WebKit at 375 px, a changed file shows "Ricarica". Real: open Dani on the phone after a deploy | 🟡 1 Dec — built |
| D2-096 | Sunday 21:00 habit report on Telegram: for each repeating activity of the week, how many times done / not done and the usual time she did it | A weekly look at her habits | Tests: counts and usual time on a fixed week; sent once on Sunday at 21:00 | ⬜ |
| D2-097 | Dashboard "Settimana": the same week in charts (done vs not done per habit, the times she did them, day by day) | She sees her week on Sunday evening | Tests on the data the charts read; browser check at 375 px and desktop | ⬜ |
| D2-098 | Sub-topic scores in the competence map (her request of 2 Dec, built outside the order): a measured area may carry `subtopics` (one score 0-100 per part, e.g. Python → classi_oop 0, file_json 15); the area panel shows them as bars above the tasks, in the order of the file. Validated with pydantic: a score outside 0-100, a sub-topic without a name, or sub-scores on an unmeasured area are refused | She sees which part of an area to work on first | Tests: scores reach the page in order and a 0 stays 0; each refusal. Browser: 375 px and desktop | ✅ 2 Dec · `5f45920` — closed on her decision ("segnala come fatta"); online on `main` (`5b7471b`); oral walk-through of the two questions pending. Six areas measured on 2 Dec |
| D2-099 | From her Telegram of 2 Dec: she asked to plan Python Essentials 2 (her question: when do I finish?) and the plan opened with "⚠️ Attenta: … entro il 05/12 (Betsy · G01 One agent) mancano 6.8 h", a deadline that has nothing to do with a February plan; also "Questa settimana:" on a plan that starts 8 Feb and "Slitta: Nulla slitta…". Cause: `verdict()` takes every at-risk deadline of every task. Now the plan answers her question: when the plan fits, the top line says it in her words, e.g. "Perfetto, pianificato: finisci lunedì 6/4"; an at-risk deadline is named only if it falls inside the plan's days; "Slitta" is left out when it says nothing; "Questa settimana" only when the plan starts this week, otherwise the period. To decide with D2-092 (soft deadlines) | A plan message that talks only about that plan | Her 2 Dec case as a test: Python in February gets "Perfetto, pianificato: finisci …" and no Betsy warning; a week replan still warns for a deadline of that week; empty "Slitta" left out | ⬜ after D2-092 (her decision, 2 Dec) |
| D2-100 | From her Telegram of 2 Dec ("perché mi dice che la cosa più importante di oggi è Betsy, se Betsy non è neanche in programma?"): "La cosa che conta oggi" was the first open task of the dashboard order, with or without a block that day. Now it is the first task of that order that has a block in today's calendar (the week review's rule: same code, or the block names the task); none → the line is left out | The morning message names a task she actually does today | Test on her 2 Dec day: no Betsy, "Integrare il database di Stylianos" named; no task in the calendar → no line; with the old rule the test fails | ✅ 2 Dec — built and online on her request; the double "Buongiorno Giulia" (title + first line) removed too |

**A real phone call** (not a notification) — now D2-070, see above needs a paid service (ntfy Pro
calls or Twilio) and a new credential: ask-first, not built until I say yes.

**Gate M18:** on a normal weekday Dani wakes me, speaks my day, reminds me of
each appointment, asks how I am in the morning and in the evening, and tells
me what is at risk before it slips.

## Stabilizzazione (7 December, my decision) — what exists must work

**Why.** On 7 Dec 69 rows were 🟡: built, tests green, never checked with me in
real use. Two broke the same day: I tapped "2 h" for a task that took 4 and
could not correct it; I told Dani I had finished a task and she sent me the
plan of the whole week until next Tuesday. **Rule of this phase: no new
feature.** Every ⬜ row below is frozen until D2-131 is closed. A bug found in
real use becomes a new row here, before the frozen ones.

**Telegram is only for quick messages (15 Dec, her decision).** "Dani mi deve
solo ricordare i task della giornata"; Telegram is for quick exchanges: "ho fatto X",
"aggiungi questo task", the real time of a task, without opening the computer.
Telegram keeps the morning message as it is ("buongiorno, oggi hai questo,
questo e questo", so she does not open the calendar), "ho finito X" → "quanto ci
hai messo?" → "vuoi anticipare Y?" (D2-130), the Fatto / Non fatto buttons and the
evening "com'è andata oggi?". She does not always follow the plan, because she
often changes it as her priorities change, so the evening answer (often a voice
message) must mark the tasks she did in Notion. Plans and reviews in the middle
of the week are not for Telegram. Open question (asked 15 Dec): does the Sunday plan
with Conferma tutto (D2-128, her request of 3 Dec) stay on Telegram or move to the app? Decision Log: `docs/DECISION-LOG-telegram-quick-messages.md`.

| ID | Build | Visible output | Verify | Status |
|---|---|---|---|---|
| D2-129 | Her 7 Dec: "se segno 2 ore e poi mi rendo conto che ce ne ho messe 4 e ho sbagliato a cliccare, non me lo fa fare". Cause: after the first answer `save_actual_time` forgets the question (`closed.pop`), so another button answers "non ho chiesto il tempo per questo task"; the question also lives only in memory and is lost when Render restarts. Now another time button under the same question replaces the saved value (her answer: a button, not the app); the open question survives a restart | The real time can be corrected | Tests: "2 h" then "4 h" → Notion holds 240, read back; the second answer says "Corretto"; after a restart the button still saves; a task never asked is still refused. Real check: she corrects one task on Telegram | 🟡 7 Dec `2cf323b` — built, tests green, walk-through done with her; ✅ after her real check on Telegram (2 h then 4 h → "Dato sovrascritto", Notion 240) |
| D2-130 | Her 7 Dec: "le ho detto sì, ho finito tutta la prima fase, e mi ha rimandato il programma di tutta la settimana fino a martedì prossimo". Cause: D2-080 runs the week review after every "ho finito X" and proposes the 7 days again. Marking the task Done was right: the next task is already in tomorrow's calendar, nothing has to be planned again. Rewritten with her on 15 Dec (Pratica). After "ho finito X" Dani asks "quanto ci hai messo?", and no week plan follows. (1) If a block of X is still in today's calendar later on, Dani asks "Alle HH:MM avevi ancora X: hai finito anche quello?" A block of the same project can be another sub-phase (D2-123), so Dani does not guess. Yes removes that block; no keeps it and Dani says nothing more. (2) If at least 30 minutes are free for the rest of today (the day ends at 20:00, or at 16:00 with a shift, D2-048), Dani adds one line: "Hai N ore libere oggi, vuoi anticipare Y?" (Y = the first open task of the priority order). (3) Her yes (option A) moves Y's next future block into today's free time, so the later day loses it. If the free time is shorter, only that much moves and the later block is shortened by the same amount. If Y has no future block, a new one is created today. Every write follows the same rules: only after her yes, no notifications, read back. The week is proposed again only on Sunday (D2-128) or when she asks (/settimana) | "Ho finito" is calm | Tests: "ho finito X" → Done, the time question, the model is not asked to plan; a later block of X today → the question, yes removes it, no keeps it; ≥ 30 min free → the line with the hours and Y; < 30 min, after 20:00 or on a shift day after 16:00 → no line; yes → Y's next block is moved to today, and the later day no longer has it, read back; a shorter free time → partial move and the later block shortened; Y without blocks → one new block today; confirming twice changes nothing more. Real check: she says "ho finito" on Telegram || ✅ 15 Dec `88b6add` — 795 tests green; closed on her decision (15 Dec: tests are enough, Dani is a personal project), her real check on Telegram happens inside D2-131 |
| D2-131 | Walk-through on her phone of the 🟡 rows she uses every day: D2-129 and D2-130 (the real time of a task, "ho finito X" on Telegram), D2-121 (quanto ci hai messo), D2-128 (Sunday plan and Conferma tutto), D2-092 and D2-124 (the week the planner makes), D2-125 (riprogramma), D2-090 (Fatto / Non fatto), D2-089 (morning briefing), D2-091 (evening check-in: her 15 Dec, she answers with a voice message naming what she did, and each of those tasks is marked Done in Notion and read back, also when it was not in today's plan). One at a time, in real use: each closes ✅ with the date of her check, or its bug becomes a new row before this one | The Dani I use every day works | Each listed row is ✅ or has a bug row; no listed row stays 🟡 | Open, done gradually in real use (15 Dec, her decision). 15 Dec: "ho finito lo studio di Betsy" on Telegram → no week plan (D2-130 ok); not marked Done because Betsy still has open work, then Dani asked for the build estimate against the portfolio deadline (she did not answer yet) |

**Was frozen until D2-131 was closed (unfrozen 15 Dec, her decision):** D2-115 to D2-120 (🟡 not in daily use
stay as they are), D2-093, D2-096, D2-097, D2-099, the gap analysis, the M10
evaluation set, M17–M19 rows still ⬜, Sprint 4–5, and everything in "Later".

**Proposed 15 Dec (her requests).** Unfrozen the same day (her decision); each one asks her first, because each one adds a channel or a
dependency.

| ID | Build | Visible output | Verify | Status |
|---|---|---|---|---|
| D2-132 | Her 15 Dec: "vorrei anche una frase motivazionale"; first WhatsApp, then (same day) Telegram: "ogni giorno una pillola motivazionale insieme al messaggio del buongiorno con il piano della giornata", never the same. Her choice A (`docs/DECISION-LOG-D2-132-motivation.md`): 100 fixed sentences in Dani's voice in `motivation.py` (made harsher after her first read: "più cattive"), one per day chosen from the date, the last line of the morning message (`briefing.py`), Sunday too; no model, no tokens | A sentence every morning on Telegram | Tests: same day same sentence; two consecutive days never the same; 100 days use every sentence once; an empty list, an empty sentence, two lines, over 140 characters and a duplicate are refused; the briefing ends with the sentence. Real: she reviews the 100 sentences, and one arrives with her morning message | 🟡 15 Dec — built, 805 tests green, each check broken on purpose is caught; ✅ after her review of the sentences and a real morning on Telegram |
| D2-133 | Her 15 Dec, after a video of a "dream planner", rewritten with her the same day (Pratica): the app's "Oggi" page as cards she reads at a glance, in place of the messages that are no longer sent on Telegram. This step: the card with today's cycle phase and the card with the day's plan in time order (events and Dani's blocks, hour by hour), from data Dani already has. Her 15 Dec: the forecasts, the week's focus and "Come stai, July?" leave the page (she answers "come stai" on Telegram); priorities and mail stay. The other cards (D2-134 to D2-138) are added one per step | Her day in one look, in the app | No new check in code (the phase and the plan already have their tests, D2-039 and D2-081; her 15 Dec: the plan list stays as it is); browser check at desktop and 375 px on real data | 🟡 15 Dec `2872c9b` — built, 795 tests green, checked at 375 px on demo data; ✅ after the walk-through with her and the check on her real data |
| D2-134 | Sleep selector on "Oggi": the hours she slept last night, set with a slider, saved in Supabase `measures` (one value per day, a second save replaces the first) together with that day's cycle phase, so the phase is kept day by day. Google Health replaces the slider later. She writes this selector herself (the first of its kind) | Last night's sleep in one move | Tests: a valid value is saved with the day and the phase; out of range (below 0, above 16) is refused; saving twice keeps one value; a failed Supabase write is shown, never hidden | 🟡 15 Dec — built on her request ("scrivi la card sonno"; written by the agent, not by her): `sleep.py`, GET/PUT /api/sleep, `sleep_hours` source `app`; the phase as `cycle_phase` = its place in 1 mestruale … 5 in arrivo (`measures.value` is a number); slider 0–12 h on the Sonno card, saved when she lets go; 901 tests green; checked at 375 px on demo data. ✅ after her real use |
| D2-135 | Energy without a selector on "Oggi" (her 15 Dec: "non lo teniamo nella dashboard giornaliera"): her answer to "come stai?" on Telegram (D2-064, energy 1 to 5) is also saved in Supabase `measures` with the day's cycle phase, so the "Salute" page shows the month's energy by phase (D2-139) and the plan can later be fitted to it. She writes this save herself (the second of its kind, after D2-134) | Her energy kept day by day with the phase | Tests: an answer on Telegram saves the energy and the phase; a second answer the same day replaces the first; a failed Supabase write is told to her, the Notion diary still saved | ⬜ |
| D2-136 | Books archive: a new Notion database (title, total pages, current page, start date, status). The pages selector on "Oggi" saves today's pages in `measures` and moves the current book on (133 + 25 = 158 of 289); the card shows the expected end date from her pages per day; tapping it opens the archive | She knows when she finishes the book | Tests: the page sum, never past the last page, the end date from the average, no current book, a Notion failure keeps today's pages in Supabase | 🟡 15 Dec `6bf8141` — back-end built (GET /api/books, PUT /api/books/pages, POST /api/books), Notion database "Dani — libri" created; card on "Oggi" `a5cfbc3` (checked at 375 px and desktop, on demo and sample data); 15 Dec fix: on her real app "validation error" — `kv.value` is text, so the list came back as a string; `read_json`/`write_json` in `memory_store.py` (also for the mail summary, D2-140), test fakes now store text like Supabase; ✅ after her real use |
| D2-137 | Supplements: she adds one by name (today only creatine; more after her blood tests); the model picks an icon for it, validated with pydantic (an invalid answer gets a plain default icon); one tick a day per supplement, saved in `measures` | Today's supplements ticked | Tests with a fake client: a valid icon, an invalid answer, a tick saved once a day | 🟡 15 Dec `4cccfd9` — back-end built (GET/POST /api/supplements, DELETE /api/supplements/{name}, PUT …/tick); her 15 Dec: a real icon, not an emoji: the model picks a Lucide icon name from a fixed list, else "pill"; card on "Oggi" `a5cfbc3` (checked at 375 px and desktop, on demo and sample data); 15 Dec fix: on her real app "validation error" — `kv.value` is text, so the list came back as a string; `read_json`/`write_json` in `memory_store.py` (also for the mail summary, D2-140), test fakes now store text like Supabase; ✅ after her real use |
| D2-138 | Card "obiettivo del trimestre" on "Oggi" (her 15 Dec: in place of the motivational sentence, which stays in the Telegram morning message, D2-132): the quarter's goal she will give, read from her context, shown at the top | The quarter's goal every day | Tests: the goal shown; no goal → the card says where to write it | ⬜ |
| D2-139 | Charts on the "Salute" page (built in another session): sleep, energy, pages and supplements by week, switchable to month or a chosen period, each value coloured by the cycle phase it was saved with; every "Oggi" card opens its chart. Her 15 Dec details: sleep — the hours slept this month; supplements — how many taken this month, whether every day, whether on time; energy — a line of her energy over time with the cycle phases written above it as a timeline.  Starts after the Salute page is merged, so two sessions do not change the same files | Her energy and sleep across the cycle | Tests on the series by week, month and period; browser check at 375 px | 🟡 16 Dec — built on her request ("le card, quando ci clicchi sopra, i dati si salvino e portino alla dashboard salute, e nella dashboard salute ci siano tutti i grafici"): `health_series.py` (week Mon–Sun, month, a chosen period up to a year; one entry a day, None where nothing was saved, days after today not counted; her slider wins over Fitbit; the saved phase wins over the estimate), `GET /api/health/series`; `web/health.js`: one period switch, sleep / supplements / pages as bars and energy as a line with the phase timeline above, each day coloured by its phase (palette checked with the dataviz validator; names always written, a table of the days); a save on an Oggi card (sleep, supplement tick, pages) opens its Salute section, the reading card opens Salute too (archive there). Not yet: the time she takes supplements (not saved). 926 tests green, mutations caught; browser check at 375 px and 1366 px on demo and on fixed sample data. ✅ after her real use |
| D2-140 | Mail summary on "Oggi" (her 15 Dec: "io non voglio vedere le mail… voglio solo il riassunto, tipo ti è arrivato il coso di Amazon, hai una mail nuova da Gel che dice questo… se no me le vado a leggere su Gmail"): no list of mails. The model reads sender, subject and first lines (mail text marked as untrusted data, never instructions) and returns, validated with pydantic, a few short lines of what matters, grouped (e.g. orders and deliveries, people, school, work); newsletters and ads are left out. Built on the morning mail digest proposed on 26 Nov | What matters in her mail, in a few lines | Tests with a fake client: a valid answer gives the grouped lines; an invalid answer is refused and the card says so; no mail; an instruction inside a mail is not followed | 🟡 15 Dec `f7d47ce` — back-end built (GET /api/mail/summary); card on "Oggi" `a5cfbc3` (checked at 375 px and desktop, on demo and sample data); 15 Dec fix: on her real app "validation error" — `kv.value` is text, so the list came back as a string; `read_json`/`write_json` in `memory_store.py` (also for the mail summary, D2-140), test fakes now store text like Supabase; ✅ after her real use |
| D2-141 | Her 15 Dec: the cycle phase has a start and an end date. `cycle.py` finds the first and last day of the current phase with the same rule as the phase name (luteal ~14 days counted back from the next start, ovulation 3 days, the period from her settings; checked against MSD Manuals); a late period has a start and no end until she says it started. The "Oggi" cycle card shows "dal … al …" | The phase with its dates | Tests: start and end of each phase, a later cycle, a late period without an end; the state has the dates as text. Code broken on purpose is caught | 🟡 15 Dec — built in the D2-133 session before the merge; ✅ after her walk-through |
| D2-142 | The "Salute" page (her 15 Dec, this session): a page of its own in the app, next to Home, with one section per measure (sleep, energy, supplements, books, cycle, workouts). Each "Oggi" card opens its section; a section without data yet shows a placeholder, never invented numbers. The charts come in D2-139, the data in D2-134 to D2-137 | A health page reached from every Oggi card | Tests: the page lists its sections; a missing source → placeholder. Browser check at desktop and 375 px | 🟡 15 Dec — built: `health.py` (the sections in her order, a placeholder when there is no data), `/api/health`, the Salute page in the menu, the Oggi cycle card opens `#salute/ciclo`; 819 tests green, the code broken on purpose is caught (placeholder with data, wrong order, an invented 0); checked at 1366 px and 375 px on test data. ✅ after her walk-through |
| D2-143 | Her 15 Dec: workouts in the year on the Salute page: 1 Jan–31 Dec, target 208 (gym 4 a week: Monday upper, Tuesday legs, Thursday upper, Friday legs; plan fixed in the app, changed in Settings). "N / 208", tapped: the workouts expected by today, behind or ahead, skipped by 31 Dec at her pace. Marked by her only (Fitbit logs walks too), with the button or "ho fatto allenamento" on Telegram, one a day. Skipped by week, Monday–Sunday: moved days are fine if the week has 4; a week with 3 has 1 skipped; a 5th adds to N (209 / 208) but does not make up another week, and the target stays 208 | Workouts done / 208 with the skipped ones | Tests with fixed dates: a mark adds one and is read back; a second mark the same day changes nothing; button and Telegram count the same; weeks with 4, 3 and 5; the running week not counted yet; expected by today; the 31 Dec projection; 1 Jan from 0; the plan from Settings. Real: she marks a workout | ⬜ |
| D2-144 | Her 15 Dec: classes on the Salute page, apart from the 208: Tuesday dance, Wednesday step, Sunday morning zumba (in the same Settings plan); she marks a class as done | Classes this week and this year | Tests: a class mark saved and read back; it does not change the 208; one mark per class per day | ⬜ |
| D2-145 | Her 15 Dec: steps on the Salute page, typed by hand for now (one value a day, a new value replaces it); Fitbit/Google Health fills it later and the card says where the number came from | Today's steps | Tests: a typed value saved and read back; a second value replaces it; no value → placeholder, never an invented 0 | ⬜ |
| D2-146 | Her 15 Dec: with the IUD she does not always notice the start, and she talks about it with her gynaecologist. From the expected start day (`next_start`), every evening with the evening check-in (21:00, or 30 min after a late shift, D2-063) Dani asks on Telegram "oggi ti dovrebbe arrivare il ciclo, fammi sapere se parte" with "È partito" (confirmed start, phases counted again) and "Non ancora"; after "Non ancora" she asks again the next evening with the days late, until "È partito" | The period message every evening until it starts | Tests with a fake sender and fixed dates: none before the expected day; one on the expected evening, never twice a day; again the next evening after "Non ancora"; "È partito" confirms, is read back, and the messages stop. Real: it arrives on her phone || 🟡 16 Dec — built on her request: `period_check.py` (the expected day: a start not confirmed is itself expected, a confirmed one expects the next a cycle length later; the text with the days late); with the evening check-in, once a day (also after a restart: kv `period_asked`), buttons "È partito" (same as "È iniziato oggi": confirmed start, into the history) and "Non ancora". Tests with a fake Telegram and fixed dates, mutations caught. ✅ when it arrives on her phone |
| D2-147 | Her 15 Dec, for her gynaecologist: a cycle card on the Salute page: the history of her cycles (expected start, real start, days late, length), the averages and a chart. Every confirmed start ("È iniziato oggi", "È partito") is saved with the date that was expected; today only the last start is kept | Her cycles, averages and a chart | Tests: a confirmed start added with its expected date and read back; two confirmations the same day add one; averages on fixed histories; empty history → placeholder. Browser check | 🟡 16 Dec — built on her request: (16 Dec, her request: the history's averages — rounded, inside 20–45 and 2–10 — replace the cycle and period lengths in Settings at every change, and Settings says so) `cycle_history.py` (one entry per real start with the expected date and an optional end, kept in Supabase kv `cycle_history`, so a restart keeps it); "È iniziato oggi" and a newly confirmed date in Settings add a start with the date Dani expected (the same start twice adds one); past cycles typed by hand (start, optional end), "Finito oggi" on the last one, × removes a mistake; a failed Supabase write is told. Salute → Ciclo: average cycle length (finished cycles only), period length and days late, one bar per finished cycle, the table newest first. 943 tests green, four mutations caught; browser check at 375 px and 1366 px on demo data. ✅ after her real use |
| D2-148 | Her 15 Dec: the cycle she set was lost at every reload. Render's free disk is wiped at every restart, so `data/settings.json` vanished: the settings are now also kept in the memory store (kv `settings`, Supabase) and brought back when the file is missing. The Salute page draws the same live cards as Oggi (cycle, sleep, supplements) instead of placeholders | Settings that survive a restart; Salute = Oggi cards | Tests: the cycle survives a wiped settings file; a broken copy in kv never stops Dani. Browser check (demo): Salute shows cycle, sleep slider and supplements | 🟡 15 Dec — built; 16 Dec her report: the dates were still lost (4 times). Two holes fixed: the kv copy was read once at start and a failed read was given up, so the next save of the empty defaults (any save: Settings, a hidden event, a rejected block) overwrote the good copy; and a failed kv write was only printed. Now Supabase is the source of truth (read at start, read again while it does not answer), nothing is saved until it has been read (503), a failed write is told (502), and Settings says "Salvato su Supabase". Tests: Supabase slow at start never erases the cycle; a failed write is told; the kv copy wins over an old file; each hole put back on purpose is caught. ✅ after her check on Render |
| D2-149 | Her 15 Dec: "Priorità" was the whole ordered task list, not priorities: Oggi shows only the first 3 ("Le 3 priorità di oggi"), the rest stay in Notion. On top of Oggi, the goal of the month from her "Piano 2027" document (`goals.py`, `/api/goal`), with the 3 goals of the year under it; before January it shows January's as the next | Goal of the month; 3 priorities | Tests: each 2027 month has its goal; December 2026 shows January as upcoming; 2028 → none; `/api/goal` served. Browser check (demo) | 🟡 15 Dec — built |
| D2-150 | Her 16 Dec: "tutti i dati devono stare su Supabase e non su Render" (before moving Dani to the paid Render plan, so the server no longer sleeps). With `SUPABASE_URL` set, the settings live only in Supabase (kv `settings`) and in this process's RAM: `data/settings.json` is never written or read on Render; the file is used only without Supabase (local, demo, tests). The refresh loop reads them through the app, not the file. Also fixed: saving the Settings page reset the rejected blocks and the postponed tasks (the page rebuilt the settings from what it shows) | No Dani data on Render's disk | Tests: a save with Supabase writes no file and is read back; an old file on disk is ignored; a Settings save keeps rejected and postponed tasks; the refresh loop reads the Supabase copy. Each check broken on purpose is caught | 🟡 16 Dec — built, 933 tests green; ✅ after her check on Render (save the cycle, redeploy, the dates are still there) |
| D2-151 | Her 16 Dec: "Chi sono e come pianifico", "Chi è Dani", the mood diary, the week's focus and the token usage move from Notion to Supabase ("devo essere sicura che venga letto"); tasks, projects, the books archive and the parked ideas stay in Notion. One kv entry per item (`mood:<day>`, `focus:<monday>`, `usage:<day>\|model\|kind`, `page:life`, `page:character`) in the kv table that exists, so no SQL to run (`supabase_stores.py`). The first start with Supabase copies what Notion holds, once, never over what Supabase has; a failed Notion read is tried at the next start. The two pages are edited in Settings; a save is read back before "salvata" | Her pages and diary in Supabase | Tests: diary, focus and usage saved and read back after a restart; a second diary entry replaces the first; old and broken entries skipped; a failed usage save is kept for the next flush; pages saved and read back, an unknown page or a text too long refused; the copy from Notion never overwrites and is retried after a failed read; a refused page save is told. Each check broken on purpose is caught. Browser check (demo, a fake Supabase) at 1366 and 375 px | 🟡 16 Dec — built, 964 tests green; ✅ after her check on Render: the Settings page shows her two pages copied from Notion |
| D2-152 | Her 16 Dec: a weekly backup of Supabase, somewhere she can download it, with no messages ("Telegram mette troppo rumore"). A GitHub Action in a private repository `dani-backup` reads the four tables every Sunday at 22:47 and commits them (her two pages also as Markdown); secrets (token, secret, password) left out; an empty read never replaces a good backup (the job fails and GitHub e-mails her); `restore.py` puts chosen kv entries back after her yes. Code ready in `backup/` (see `backup/DA-FARE.md`) | Every Sunday a copy of her data she owns | Tests: every table and her pages written; secrets left out; the key headers; reading page by page; an empty read refused; restore only after her yes. Each check broken on purpose is caught | ⬜ to do (her 16 Dec: "segnalo da fare, adesso non ho tempo"): create the private repo, give the Claude app access, publish `backup/`, add the two secrets, first run by hand |
| D2-153 | Her 16 Dec: Dani as a remote MCP server (Streamable HTTP, `/mcp` on the same Render service), added in Claude as the custom connector "Dani", for an iPhone widget with her day as tasks. Two tools: `get_today(date, timeZone)` (readOnly) — the Notion tasks with Due Date that day (any status), her events and her shifts (work calendars), stable ids, all-day first then by time, ISO 8601 with offset, null when all-day; `complete_task(id, done)` (not readOnly, not destructive, idempotent) — Done, or back to Not Started. OAuth 2.1 only for her: dynamic registration limited to Claude's and a local Inspector's redirect, a passphrase page (only its PBKDF2 hash on Render, `DANI_MCP_PASSPHRASE_HASH`), 5 wrong tries lock it 15 minutes, tokens as hashes in Supabase. A source that does not answer is an error, never an empty list; 10 s per source, at most 200 items | The connector "Dani" in Claude | Tests: both tools through the MCP protocol and over HTTP with the whole OAuth flow (401 without token, wrong passphrase, lock, code used once, PKCE, refresh rotated, foreign redirect refused); each check broken on purpose is caught (15 of 15). MCP Inspector (CLI) on the local demo server: tools/list with the annotations, get_today, complete_task, an error. Real: after the merge and the hash on Render, Claude connects and get_today shows her real day | 🟡 16 Dec — built, 1002 tests green; ✅ after her check from Claude |

## Automazione per flussi (17 December, her idea) — to plan when she has time

Her 17 Dec, after three reels of another creator's assistant ("Mark"/"Jarvis":
it finds brands, writes the first mail, sends the invoice and the links on its
own, labels every mail with its step; a voice call from the phone; a
"Headquarter" of specialist agents): "voglio che automatizzi un po' tutto".
Her method: first an inventory of every flow Dani must do, then each flow built
and tested **on its own**, so one automated thing at a time ("una singola cosa
non crea danni"). What made those reels look better is not the number of
agents: one flow done end to end, by voice, with a visible trace of each step.

| ID | Build | Visible output | Verify | Status |
|---|---|---|---|---|
| D2-154 | Inventory of Dani's flows, with her: for each flow its trigger (time, message, event), the steps, what Dani does alone and what needs her yes, the visible trace it leaves, what exists today (✅/🟡 rows) and what is missing. Then the order in which the flows are made solid one at a time. Open decision for the same session (Decision Log): one agent with one tool set per flow, or a specialist agent per flow (today "Later" point 6; Dani 1.0 with 11 agents became impossible to control) | `docs/FLOWS.md`, the list of flows in her order | She reads the list and confirms each flow and its order; the agent-per-flow question is answered in a Decision Log | ⬜ when she has time (her 17 Dec) |

## Sprint 4–5 (16 November – 18 December) — Dani on a real week

Milestones only; steps get IDs when the sprint starts.

- **M10 — Dani follows all my rules.** The evaluation set grows to about 20
  real cases (no Sundays, max 7 hours, one free hour during lessons, stop by
  20:00, **on restaurant days stop by 16:00** — the shift starts at 17:00 and
  she gets ready from 16:00, so the hour before a shift is never planned —
  cycle phase, "I'm tired"). Her morning routine (5:45–9:00: routine, travel,
  gym, travel) comes from the calendar and the context; mornings start at
  9:30–10:00 when there is no lesson. Study: F6, D-D.
- **M11 — Dani says what slips.** When something moves, Dani moves the next
  roadmap tasks in order into the first free slot and lists what slips and how
  far. Study: D-D.
- **M12 — Skill or descriptions (Ruud, 3 Nov).** Run the evaluation with tool
  descriptions only, then with a skill; keep the skill only if the numbers
  improve. Decision Log. Study: D-A.
- **M13 — Priority written back to Notion** (old V4 M06), if there is time.
- **Real-week test:** one week planned only with Dani, measured against what I
  actually did. This is the portfolio proof.

### Additions confirmed 10 November — toward the real assistant

Confirmed by Giulia on 10 November. After the dashboard core, in this order.
Milestones only; steps get IDs when each one starts. These pull parts of
"Later" #2 and #5 forward and add the integrations the final goal needs that
no version named yet (Gmail, body signals).

- **M14 — Context under my control** (pulls "Later" #2 forward, builds on
  D2-030). Everything Dani knows about me lives in files I own: `rules.md`
  (planning rules, already D2-030) plus a memory document (goals, preferences,
  standing facts) that I can read, correct and delete, versioned in git,
  loaded into the system prompt. Nothing about me is stored anywhere else.
  Gate: I can point at every sentence of context Dani uses, change it, and the
  next answer reflects the change. Study: D-A.
- **M15 — Dani reads my mail (Gmail, read-only).** A Gmail scope that can only
  read; triage and a short summary of what needs me in the morning briefing.
  No reply, no send, no label changes. Mail content is data, never
  instructions. Gate: the morning summary names the real mails that need an
  action, verified against the inbox. Decision Log: personal OAuth (a service
  account cannot read a personal Gmail) — a new credential class, so it is a
  stop condition. Study: D-F.
- **M16 — Dani knows my energy (body signals).** Phase 1: manual input (cycle
  phase, "I'm tired") already in the M10 rules — no new integration. Phase 2:
  automatic through the **Fitbit Web API** (my device is a Fitbit; the Google
  Fit API is shut down and Health Connect has no cloud API). Fitbit needs its
  own OAuth app and token — a new credential class, so a Decision Log on the
  exact scopes (sleep, activity; read-only) when the step starts. Gate: the
  plan for a low-energy day is visibly
  lighter, and I can see which signal caused it. Study: D-F.

**Drafting mails (preview → yes → send) stays in "Later" #5:** writing on my
behalf to other people is a wider authority than writing in my own calendar,
and comes only after M14 (context) and M15 (read) are solid.

## Later (after December)

In the order that moves Dani toward the final goal.

1. **Dani never stops working:** a rule-based answer when the model or the key
   fails, and the route (model or rules) shown in every answer.
2. **Dani remembers me:** my goals, preferences and history, which I can read,
   correct and delete; Dani's personality. (Partly pulled forward as M14.)
3. **Dani starts by itself:** a morning briefing, reminders for recurring
   duties (rent, DUO, insurance), triggers on time and on events.
4. **Rules for what Dani may do alone:** limits I set and can revoke.
5. **Dani does things for me:** writes emails, keeps the shopping list, buys,
   books and calls — always within my rules. (Reading mail pulled forward as
   M15; writing mail stays here.)
6. **More agents:** MCP toolboxes, a supervisor and specialist agents, when one
   agent is no longer enough.
7. **Dani for others:** the same app configured for a small company's tools
   and rules (MG Integration).

The full V3 rows stay in git history (commit `a3e346d`) and in the September
portfolio page "Dani roadmap evolution: phases → versions → Dani 2.0". V4 is in
git history (commit `f687d37`).

## Decisions to record (Decision Logs for Sprint 3)

- **Python back-end + the old PWA front-end**, instead of reviving the old
  TypeScript Worker or building a new UI. (D2-031, D2-036)
- **Google service account instead of personal OAuth**, already used in the
  first Dani: no token that expires every 7 days in testing mode. (D2-027)
- **Dani may write in my real calendars, not only in a Dani calendar**, because
  "move this call" is the core use; the safeguard is preview → yes → read-back.
  This widens Dani's authority, so it is a stop condition and needs my explicit
  yes. (D2-033–D2-035)
- **Whisper through the OpenAI API** for voice: a second provider and a second
  key, next to DeepSeek for the chat. (D2-037)

## Old ID → new ID (V4 → V5)

| V5 | V4 | Note |
|---|---|---|
| D2-024 | D2-026 | Task model; energy and priority dropped, area added |
| D2-025 | D2-027, D2-028, D2-029 | token, fixture and mapping in one step |
| D2-026 | D2-030 | `read_tasks` on Notion |
| D2-027–D2-029 | D2-038, D2-039 | calendar via service account instead of the iCal address; all calendars |
| D2-030 | D2-036, D2-037 | rules in a file in the prompt instead of a memory document and a store tool |
| D2-031 | D2-047 (part) | HTTP chat, now local first |
| D2-032 | D2-024, D2-025 | evaluation set and one command |
| D2-033–D2-035 | D2-031–D2-033, D2-044–D2-046 | one preview → yes → read-back path for calendar and Notion |
| D2-036 | — | new: the first Dani's front-end, reused |
| D2-037 | D2-054 | Whisper |
| D2-038 | D2-047 | Render, behind a key |
| M10–M11 | D2-040–D2-043 | free time and planning are done by the model and checked by code and evaluations |
| M12 | D2-034, D2-035 | skill vs descriptions, after the demo |
| M13 | D2-031–D2-033 | priority write-back |

Moved to "Later" or dropped: the free-time algorithm (D2-040), the memory
document (D2-036), the phone shortcut (D2-049, the PWA replaces it).

## Global stop conditions

Stop and ask me (and propose a Decision Log) if a change:

- adds more than one new concept to the active step;
- expands data, credentials, retention or authority (for example a token that can write);
- sends, books, cancels or pays without my explicit yes;
- cannot be externally verified;
- cannot be explained by me after the session.

## Changes

| Date | Change |
|---|---|
| 2026-11-03 | V4 after Ruud's feedback: Notion first, skill after; December scope cut to the planning product; steps renumbered in build order; no letter suffixes |
| 2026-11-04 | V5: a working chat app by 13 Nov (Notion, all Google calendars, rules in the prompt, preview → yes → write, the first Dani's PWA, Whisper, Render); theory inside the steps; planning by the model, checked by code and evaluations; Sprint 4–5 as milestones |
| 2026-11-10 | Dashboard v2 built outside the order, by my decision: new rows D2-039 to D2-046 appended (no renumbering of D2-024–D2-038); they partly cover D2-030, D2-031, D2-036, D2-037; D2-046 merges D2-027 and D2-033–D2-035. Six Decision Logs in `docs/DECISION-LOG-dashboard-v2.md` |
| 2026-11-10 | Revision after the dashboard v2: M05–M09 rows covered by the MVP and D2-039–D2-046 marked ↪; new rows D2-047 (Eitje shifts), D2-048 (Fontys), D2-049–D2-050 (accept, reject and move planner blocks), D2-051 (Whisper live); D2-032 and D2-038 keep their IDs and close Sprint 3 |
| 2026-11-10 | Giulia's feedback on the live dashboard: the pasted context alone did not change the plan. New rows D2-048 (day rules in the planner: 09:30 start, 16:00 on shift days), D2-049 (settings act at once) and D2-050 (event actions from the dashboard) inserted after D2-047; the ⬜ rows after them renumbered: Fontys → D2-051, planner blocks → D2-052/D2-053, Whisper live → D2-054 |
| 2026-11-10 | Proposed M14–M16 (to confirm): context under my control (memory file next to `rules.md`, pulls Later #2 forward), Gmail read-only (new OAuth credential, Decision Log), body signals (manual first; automatic source needs a Decision Log — Google Fit API is shut down). Mail writing stays in Later #5 |
| 2026-11-10 | M14–M16 confirmed by Giulia. Her device is a Fitbit, so M16 phase 2 goes through the Fitbit Web API (read-only scopes, own OAuth app, Decision Log at step start) |
| 2026-11-10 | Gap completion on Giulia's request: the branches of the day (dashboard v2, planner rules, M14–M16 roadmap) unified on one branch; D2-052, D2-053 (accept, reject, move a planner block, preview → yes → write in the study calendar) and D2-032 (five evaluations, `python3 evals.py`) built, 🟡 pending her walk-through. Still ⬜ because they need her: D2-051 (Fontys link), D2-054 (`OPENAI_API_KEY`), D2-038 (secrets on Render) |
| 2026-11-11 | Closing scope for V1, Giulia's decision: daily walk-throughs of the 🟡 rows suspended until after the demo; D2-038 and D2-024a move after the demo (the Cloudflare snapshot is the online piece for now); new row D2-055 (new task from the chat). D2-051 closed: the Fontys link is the Canvas feed (deadlines, not lessons — lessons stay in the Università calendar). V1 closes with D2-055 and D2-054 |
| 2026-11-23 | D2-054 closed (Whisper live; phone audio sent as `.m4a`). Giulia: Dani is no longer a university project — Decision Logs, study cycle and portfolio updates are dropped; the goal is an autonomous assistant as soon as possible |
| 2026-11-23 | New milestone M17 — Dani plans my whole life, like Claude does: read tools and the tool loop (D2-056), life context file (D2-057, M14 pulled forward), top-down planning with invested free time — reading, courses (D2-058), Sunday check-in (D2-059), morning briefing on the phone (D2-060, pulls Later #3 forward). MG Integration enters as context only (scouting agent, no roadmap yet). The model is measured with the evaluations while building |
| 2026-11-23 | New row D2-057 on Giulia's request: token monitoring (input and output tokens per day, saved in Notion, a "Consumi" page). The ⬜ M17 rows after it renumbered: life context → D2-058, top-down planning → D2-059, Sunday check-in → D2-060, morning briefing → D2-061 |
| 2026-11-24 | New milestone M18 on Giulia's request — Dani is with me during the day: personality (D2-062), appointment reminders and evening check-in scheduled on ntfy (D2-063), mood diary (D2-064), forecasts (D2-065), the spoken morning call (D2-066), wake-up guard with an iPhone Shortcut (D2-067), fewer priority tokens (D2-068). A real phone call is paid: ask-first |
| 2026-11-24 | D2-069 Telegram added on Giulia's request: ntfy notifications could not be answered without opening the app; on Telegram Dani writes first and she answers there, by text or voice |
| 2026-11-25 | D2-070 wake-up call through Twilio, after Giulia overslept on 24 Nov with only a notification; her yes to the cost (~2–4 € a month with an EEA number) |
| 2026-11-25 | Focus decision: finish Dani V1 (one agent: calendar, tasks, mail, Fitbit, rules, cycle, mood, personality) before any multi-agent work; the agent team and the overnight executor become M20, after the V1 gate |
| 2026-11-25 | The deployed V1 branch (D2-069 Telegram, D2-070 Twilio call, memory, Gmail, Fitbit) merged into `main`; Render moves to `main`; `docs/SETUP.md` rewritten as a phone checklist, Twilio included (her yes to the cost) |
| 2026-11-26 | Proposed (not built): change the wake time from Telegram (`/sveglia`), saved in Supabase. Twilio runs on the free trial (30 days, 75 min, German trial number calling her Italian number) |
| 2026-11-26 | Fitbit Web API switched off by Google on 2 Nov 2026; her choice: migrate to the Google Health API after the V1 set-up, starting with an experiment on token lifetime (no weekly reconnect). Decision Log to write |
| 2026-11-26 | M15 on the Home, her request: the "Mail da leggere" card shows the last 24 hours (people first, newsletters counted, Amsterdam time, Gmail or school); Gmail's status and "Aggiorna" in Settings → Sources |
| 2026-11-26 | Proposed (her request): the model groups the mail once a day with the morning briefing and proposes actions (preview → yes); after the V1 set-up |
| 2026-11-26 | Built the same day, her request (D2-071, D2-072): the plan as one day-by-day message with all her events, a verdict computed by code ("tranquilla, riesci a fare tutto") and one "Conferma tutto" instead of one Conferma per block; a clearer calendar (short titles, contrasting background), then revised: a Google-Calendar-like grid inside the app (option B) |
| 2026-11-26 | D2-073 on her request: the chat may propose to delete events (`propose_delete`), deleted only after her "Cancella"; fixed calendars refused |
| 2026-11-30 | New rows D2-074 to D2-077 on her request, after the 29 Nov model comparison on her real data: the plan's reasoning first and whole, clean text on Telegram, all open tasks and two weeks in the prompt, her real replanning question as an evaluation. Model unchanged (DeepSeek), her choice |
| 2026-11-30 | New rows D2-078 to D2-082 (her words: "usarlo come Claude, ma personalizzato"): short morning message, mark_done from her words, week review, dashboard Oggi with mail by priority, voice understanding. Her decision (b): Dani marks tasks Done by itself, with Annulla |
| 2026-11-30 | New row D2-082 ("ripianifica" is a whole plan), found in a live test on her data: the model answered "ripianificami la settimana" with one move. Voice understanding renumbered D2-083 |
| 2026-11-30 | New rows D2-084 (what she closed this week, in the prompt) and D2-085 (search her whole Notion), her request: "deve sapere tutto di me" |
| 2026-11-30 | New row D2-086 from her Telegram screenshot (RuntimeError on "pianifichiamo la settimana"; a voice at 21:01 saved only her mood, on the version before D2-079) |
| 2026-11-30 | New row D2-087 from her Telegram: the same answer 7 times (Telegram retries a slow webhook) |
| 2026-11-30 | New row D2-088 from her feedback on the real plan: perfect plan, opening too long and different every time |
| 2026-11-30 | D2-074 to D2-088 closed on her decision ("segna tutto come fatto") after her checks on Telegram: the plan works, one answer per message, voice messages understood. The oral walk-through of the mechanisms is left for the review session with the other 🟡 rows |
| 2026-12-01 | New rows D2-089 to D2-092 from her Telegram of 1 Dec: the morning message never came (GitHub schedule hours late), reminders become a Fatto / Non fatto checklist with the time, Sunday 21:00 habit report on Telegram and in the dashboard |
| 2026-12-01 | D2-090 split: the buttons with the tap time stay D2-090; "l'ho fatto alle 8" from the chat becomes D2-091 (a new model tool, a second concept). Habit report → D2-092, dashboard Settimana → D2-093 |
| 2026-12-01 | New row D2-094 (competence map page) from her request in chat; built outside the order, published on her yes |
| 2026-12-01 | New row D2-095 (the app opens at once) from her request in chat; built outside the order |
| 2026-12-01 | New rows D2-091 (week plan only on Sunday evening) and D2-092 (the plan ignored AMEXIO) from her Telegram of 1 Dec evening; "alle 8" → D2-093, habit report → D2-096, dashboard Settimana → D2-097 (D2-094 and D2-095 were taken by the competence map and the fast app, built in another session) |
| 2026-12-02 | New row D2-098 (sub-topic scores visible in the competence map) from her request in chat; built outside the order |
| 2026-12-02 | D2-098 closed on her decision ("segnala come fatta") after the page was online on `main`; the walk-through questions (why sub-scores need a measurement, what the `.filter` in `drawAreaTasks` prevents) stay open |
| 2026-12-02 | New row D2-099 (the plan message talks only about that plan, "Perfetto, pianificato: finisci il …") from her Telegram of 2 Dec; to build after D2-092, her decision |
| 2026-12-02 | New row D2-100 ("la cosa che conta oggi" only from today's calendar) from her Telegram of 2 Dec; built at once on her request, outside the order |
| 2026-12-03 | D2-092 decided with her answers of 3 Dec (week Monday–Saturday, hours per project, the rest "a tempo perso") and built. Her other answers become two new rows: D2-115 (the split of hours from her context) and D2-116 (fixed anchors and the portfolio deadlines) — first written as D2-101 and D2-102, renumbered the same day because her Notion Tasks already hold D2-101 to D2-114 (calendar, avatar, mail, Salute, Meal prep, created on 2–3 Dec in other sessions; their rows are still missing from this file) |
| 2026-12-03 | Her planner rules (the Claude project she plans with) read into D2-092: Saturday only when Monday to Friday are full, never for the tasks outside the budgets; during a lesson only University tasks with one hour left free; Competenze stays guaranteed. The rest become rows D2-117 to D2-120 |
| 2026-12-03 | New row D2-123 (her 3 Dec): a project task's blocks follow the sub-phases of its Notion page, building weighs double, Earliest Start respected |
| 2026-12-03 | Her answer of 3 Dec (evening): plan four weeks ahead, "riprogramma X a domani", High Focus away from period and tired days, the split of hours automatic, Sunday's plan confirmed with one yes. New rows D2-124 to D2-128; D2-118 becomes D2-126 and D2-115 is carried out as D2-127 |
| 2026-12-06 | D2-128 fixed after her first real Sunday plan ("non va bene"): whole week, readable titles, no scraps, quarter-hour starts, the review note at the end. Her decision: the task deadlines are soft, the portfolio reviews stay official |
| 2026-12-07 | New phase **Stabilizzazione** (her decision): no new feature until the daily flows work. New rows D2-129 (correct the real time with another button), D2-130 ("ho finito X" asks the time and offers free time today, no week plan; changes the D2-080 rule) and D2-131 (walk-through of the daily 🟡 rows). Every ⬜ row is frozen; no renumbering, the new IDs are the next free ones |
| 2026-12-07 | D2-129 built (`2cf323b`) and merged in `main`; it closes ✅ after her real check on Telegram. Active moves to D2-130 |
| 2026-12-15 | Her decision: Telegram is only for quick messages (today's tasks in the morning, "ho fatto X", new tasks, real times, the evening check-in); plans and reviews in the middle of the week are not for Telegram (the Sunday plan: open question). D2-130 confirmed as written; D2-131 also checks that the evening voice answer marks the tasks she did. New rows D2-132 (a morning sentence on WhatsApp, channel to choose) and D2-133 (the "Oggi" page as tiles), frozen until D2-131 |
| 2026-12-15 | D2-130 rewritten with her (Pratica): Dani asks before freeing a later block of the same task; "vuoi anticipare Y?" only with at least 30 min free today; her yes moves Y's next block to today, so the later day loses it |
| 2026-12-15 | D2-130 closed on her decision (tests are enough). Her decision: new features restart now; D2-131 stays open and she does its checks gradually while new rows are built, so it no longer freezes the ⬜ rows. Active moves to D2-132 |
| 2026-12-15 | D2-132 changed with her: Telegram, not WhatsApp; the sentence is the last line of the morning message; her choice A, 100 fixed sentences chosen by date |
| 2026-12-15 | Her decision: D2-133 starts now, next to D2-132 (built in another session). D2-133 rewritten with her: "Oggi" has cycle phase, the day plan by hour, the quarter's goal, and selectors for sleep, pages read and supplements; the charts live on the "Salute" page. New rows D2-134 to D2-140 (D2-133 split; D2-138 is the quarter's goal; D2-135 energy from her Telegram answer, no selector; D2-140 the mail by category, one concept per step). Daily values go to Supabase `measures`, not Notion (Decision Log `docs/DECISION-LOG-D2-133-daily-values.md`) |
| 2026-12-15 | Two sessions in parallel: the D2-133 session merged in `main` first, so its numbering stays. This session's requests renumbered after D2-140: D2-141 phase dates (built), D2-142 the Salute page (this session, her decision), D2-143 workouts / 208, D2-144 classes, D2-145 steps, D2-146 the evening period message, D2-147 the cycle history. D2-139 gets her chart details (sleep this month, supplements on time, energy with the cycle phases as a timeline). Its duplicate Oggi page was dropped |
| 2026-12-15 | Her decision ("non è un progetto universitario, devi farli tu"): the agent writes all the code, also the first two of a repeated kind; D2-134 and D2-135 no longer ask her to write them. D2-136, D2-137 and D2-140 are built at the same time by three agents, back-end only; the "Oggi" and "Salute" design stays with the session that has her video |
| 2026-12-15 | Design review (her yes): the Oggi cards in Dani's style with the deeper glass and the card layout of her video; the cards of D2-136, D2-137 and D2-140 built (`a5cfbc3`) |
| 2026-12-15 | Her report: "validation error" when adding a supplement, and no way to set her sleep. D2-137 fixed (kv stores text: JSON is now encoded and decoded in `memory_store.py`); D2-134 built on her request |
| 2026-12-15 | Her report: the cycle is lost at every reload, the Oggi cards are not on Salute, the priorities are a plain task list, and the monthly goals of "Piano 2027" should be on Oggi. D2-148 and D2-149 added and built in this session |
| 2026-12-16 | Her request: all of Dani's data on Supabase, none on Render's disk, before the paid Render plan. D2-150 added and built |
| 2026-12-16 | Her request: her two pages, the diary, the focus and the token usage move from Notion to Supabase; tasks, projects, books archive and parked ideas stay. D2-151 added and built |
| 2026-12-16 | Her request: a weekly backup on GitHub, not on Telegram. D2-152 added; code ready in `backup/`, the repository to be created by her |
| 2026-12-16 | Her request: every Oggi card saves and opens Salute, and Salute has all the charts. D2-139 built in this session (the Salute page was already merged); the reading card now opens Salute instead of toggling the archive in place |
| 2026-12-16 | Her report: the cycle dates entered 4 times were lost. D2-148 reopened and fixed in this session (Supabase is the source of truth for the settings) |
| 2026-12-16 | Her request: D2-147, the cycle history, built in this session; her past cycles can be typed once by hand, and each start and end is kept in Supabase |
| 2026-12-17 | Her idea after three reels of another creator's assistant: automate Dani flow by flow. New row D2-154 (inventory of the flows, then one flow at a time; agent-per-flow to decide in a Decision Log), in a new section "Automazione per flussi", to do when she has time. Next free ID, no renumbering |
| 2026-12-16 | Her request ("dobbiamo fare entrambe le cose"): the history's averages now set the lengths in Settings (D2-147), and D2-146, the evening period question on Telegram, built in this session |
| 2026-12-16 | Her request: a remote MCP server for Claude and an iPhone widget ("Dani"). D2-153 added (MCP was in "Later": her explicit ok, Render and the `mcp` SDK approved by her) and built; Cloudflare Workers not used (Decision Log D2-153) |
| 2026-12-16 | ID clash: the weekly backup (another session) and the MCP server were both D2-152 on main. The MCP server becomes D2-153 (the backup keeps D2-152). On Render the MCP server's wrapper had replaced `app`, so the refresh loop failed (`'function' object has no attribute 'state'`) from 14:40 UTC: fixed, and each MCP and OAuth request is now logged (no codes or tokens) |
