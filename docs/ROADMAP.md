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

Rewritten on 6 December 2026 after the second code review (her request: "rifai
tutta la roadmap e ci assicuriamo di completare le fasi che mancano"). The
detailed rows below keep their history; this section is the one to read.

| Field | Value |
|---|---|
| Closed ✅ | D2-001 to D2-023, D2-051, D2-054, D2-057, D2-074 to D2-088, D2-098, D2-100, D2-129. Gates M01, M02, M03 passed in code |
| Last closed | D2-129 — code review and the bugs it found (6 Dec, `7f0da57`) |
| **Active** | **D2-093** — "L'ho fatto alle 8": a late tick keeps the real time |
| Built 🟡, waiting for her check | 51 rows: D2-130 (her two questions on the mutation review) and five groups (table below). Each closes with her walk-through or her real check, not with more code |
| To build ⬜ | 17 rows, in the order of the table "What is left to build" |
| Online | Render deploys `main`. `main` is at D2-128; D2-129 and after are on the branch until she says "pubblica" |
| Study objectives to review | F1 Testing (oral check pending), D-A on M01–M03, F2, F3 |

### Built 🟡 — what each group needs to close

| Group | Rows | What closes it |
|---|---|---|
| The live app (10–11 Nov) | D2-039 to D2-050, D2-052, D2-053, D2-055 | One walk-through of the app with her: settings, tick with Annulla, chat, calendar write after yes, new task |
| Dani plans her life (23–26 Nov) | D2-056, D2-058 to D2-060, D2-065, D2-068, D2-071 to D2-073 | A real "pianificami la settimana" on Telegram with her data, checked against her rules |
| Dani talks first (24–25 Nov) | D2-061 to D2-064, D2-066, D2-067, D2-069, D2-070 | One real day: briefing at 06:30, reminders, evening check-in, wake-up call (needs the Twilio variables) |
| The day as a checklist (1 Dec) | D2-089 to D2-091, D2-094, D2-095 | One real week of Telegram messages without a miss |
| Her planner rules (3 Dec) | D2-092, D2-116, D2-117, D2-119 to D2-128 | Sunday 18:00: the week's plan arrives, she confirms it, the blocks are right in her calendar |

### What is left to build ⬜ (proposed order)

| Order | Rows | What | Waiting for |
|---|---|---|---|
| 1 | D2-093 | "L'ho fatto alle 8": a late tick keeps the real time | — (active) |
| 2 | D2-096, D2-097 | Sunday 21:00 habit report; the Week dashboard in charts | — |
| 3 | D2-099 | System prompt and life context in the repo (a Decision Log first) | her decision |
| 4 | D2-101 to D2-103 | Calendar like Google: weeks at once, drag with Annulla, tap to create | — |
| 5 | D2-106 to D2-108 | Mail becomes actions: the day's count, application replies, mail → task | — |
| 6 | D2-109 to D2-111 | Health through Google Health (D2-109 is her experiment, no code) | her Google Cloud project |
| 7 | D2-112 to D2-114 | Meal prep: the week's meals, the shopping list, the cooking blocks | her recipes in Notion |
| 8 | D2-104, D2-105 | Dani's avatar, then talking with it | her picture |
| 9 | — | Gap analysis and the M10 evaluation set (~20 real cases) | — |

### To decide (from the 6 Dec review, no code until her answer)

- **The first CLI agent** (`main.py`, `agent.py`, `tools.py`, `skill.py`, `tracing.py`, `answer.py`, D2-007 to D2-023): Dani no longer uses it; it is the evidence of gates M01–M03. Keep it as a study record, or move it to an `archive/` folder.
- **The static dashboard** (`python3 dashboard.py` → `dashboard.html`, `render.py`, `planner.plan_study_blocks`, MVP of 5 Nov): replaced by the live app on 10 Nov. Remove it (about 400 lines and their tests), or keep it.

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
| Reads my Fitbit (sleep, activity) | M16 → D2-109 to D2-111 (Google Health) | 🟡 25 Nov built: read-only scopes, rotating token in the memory store, /fitbit/connect; last night's sleep in the briefing and a short night lightens the plan. Waiting for the Fitbit app |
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

**Proposed 26 Nov (her decision, option A): Google Health API instead of Fitbit Web — now D2-109 to D2-111.** Google switched off the Fitbit Web API and its OAuth endpoints on 2 Nov 2026, so the M16 Fitbit code cannot connect. Goal: all her health data (sleep, activity, heart rate) without reconnecting every week. First an experiment, no code: a Google Cloud project with the consent screen *In production* but unverified (personal use, one user), one consent, and check that the refresh token survives more than 7 days (Testing mode expires it after 7; Health scopes are restricted, so Google may refuse an unverified app). If it holds: the code and a Decision Log (provider change Fitbit → Google Health). Until then sleep comes from the mood diary.

**Proposed 26 Nov (her request): the morning mail digest** (now D2-106 to D2-108, 2 Dec). Once a day, with the 6:30 briefing: the model reads sender, subject and first lines of the night's mail (marked as untrusted data, never instructions) and returns, validated with pydantic, groups chosen from her mail and her Notion context (e.g. work and applications, school, money, shopping, people, newsletters), one summary line per group, and proposed actions ("new application from X — add it to the list?"). The digest goes into the Telegram briefing and the Home card, saved in Supabase so a restart neither loses nor recomputes it. A Yes goes through the existing preview → yes → write path (D2-055); Dani never replies to or sends mail. An invalid model answer falls back to the plain list. Assumed (to confirm): actions are Notion tasks only, calendar events later. Built after the V1 set-up. Decision Log: classification by the model instead of rules.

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
| D2-128 | Her 3 Dec: "la domenica mi manda il riepilogo della settimana prossima; le dico sì e lei conferma i blocchi e li segna su Google Calendar". Sunday evening Dani sends on Telegram next week's planned blocks, day by day, with Conferma tutto; her yes creates them in the study calendar (title with the step, description with ID and definition of done, no notifications) | One yes a week | Tests: on Sunday at the hour the message goes once; Conferma tutto creates every block once with its description; a failed write keeps the blocks not created | 🟡 3 Dec — built: the minute clock sends it on Sunday from 18:00 (or at the first minute Render is awake after it), once (remembered in the memory store); `week_plan` turns the planner's blocks of next week into one PlanProposal with the hours and reason of D2-127; Conferma tutto writes each block with its description |
| D2-129 | Her 6 Dec: "fai review codice e sistemiamo tutto quello che abbiamo costruito fino ad ora". A code review of everything built, and the bugs it found fixed, no new feature: (1) saving Settings wiped her rejected blocks and postponed tasks; (2) two quick yeses on the same plan (double tap, or the page and Telegram) could write its blocks twice in the real calendar: one yes at a time (a lock); (3) one unexpected error ended the background loop, and with it every reminder and the briefing until a restart: a failed round is printed and the loop goes on; (4) a timeout while an answer is read was not turned into a clear error in the network clients (Notion, Google, Telegram, ntfy, Twilio, Supabase, Fitbit, iCal); (5) Gmail had no timeout and a network failure was a 500 on the Home; (6) PIN and webhook secrets compared in constant time; (7) her estimates learn from the newest 100 Done tasks; misplaced comments in `live.py` | Fewer silent failures | Tests: each fix has a test that fails on the old code (13 new, 774 green) | ✅ 6 Dec `7f0da57` — closed on her word ("chiudila pure") |
| D2-130 | Her 6 Dec: "ricontrolla tutto da capo… ogni riga di codice sia essenziale… hai rotto ogni riga di codice e ti sei assicurato che funzioni". A second review: code nobody calls is removed (coverage and `vulture`), every product module goes through mutation testing (`mutmut`, now on all 45 modules), and each surviving mutant is killed by a test or shows a line that is not needed | Every line has a reason | `mutmut results` lists no surviving mutant that is not explained; `python3 -m pytest -v` green | 🟡 6 Dec `764ca78` — built: 2 bugs fixed (a task without estimate lost from the plan; the cut plan message 1 character over Telegram's limit), 176 new tests (950 green), 10,038 mutants, every survivor kind explained in `docs/MUTATION-REVIEW-D2-130.md`; server.py by coverage (mutmut runs out of memory on it). Closes with her two questions |
| D2-093 | "L'ho fatto alle 8": in the chat she says she did a task of today at a given time; Dani saves done with that time on the reminder of that event (not the time she writes) | A late tick keeps the real time | Tests: the time from her words is saved; an unknown task or a time in the future is refused | ⬜ |
| D2-094 | Competence map (her request of 1 Dec, built outside the order on a branch): page "Competenze" with a wheel like the "ruota della vita"; the end of each slice is the level needed for a part-time AI Engineer interview, the filled part is today's measured level; next to it the area to start from (by priority) and its main tasks. Data in `competences.json`, validated with pydantic; an unmeasured area stays empty, never 0. Targets from real NL vacancies (ML6, OWOW, EY, Envalue, Codehive) | She sees where she is and where to arrive | Tests: valid file, focus by priority, reached areas skipped, every broken file refused, endpoint behind the PIN. Browser: 375 px and desktop | 🟡 1 Dec — online on `main` after her yes ("pubblica"); walk-through of the mechanism pending |
| D2-095 | The app opens at once (her request of 1 Dec: "ci mette un botto per caricarsi", phone and computer; built outside the order): a service worker (`web/sw.js`) opens the page from the device's copy and checks the server in the background, offering "Ricarica" after a deploy; the last `/api/state` is saved on the device and drawn before the server answers; the Google fonts load in parallel (no `@import` chain). Cause measured: the server answers in ~0.1 s when awake, the wait is Render free waking up after a deploy or a sleep, with nothing on screen meanwhile | Dani opens without the blank wait | Test: `sw.js` served at `/`, checked on every open, keeps only files that exist in `web/` and never `/api`. Browser: with the server unreachable the app opens in ~40 ms with the saved tasks (Chromium), the service worker runs in WebKit at 375 px, a changed file shows "Ricarica". Real: open Dani on the phone after a deploy | 🟡 1 Dec — built |
| D2-096 | Sunday 21:00 habit report on Telegram: for each repeating activity of the week, how many times done / not done and the usual time she did it | A weekly look at her habits | Tests: counts and usual time on a fixed week; sent once on Sunday at 21:00 | ⬜ |
| D2-097 | Dashboard "Settimana": the same week in charts (done vs not done per habit, the times she did them, day by day) | She sees her week on Sunday evening | Tests on the data the charts read; browser check at 375 px and desktop | ⬜ |
| D2-098 | Sub-topic scores in the competence map (her request of 2 Dec, built outside the order): a measured area may carry `subtopics` (one score 0-100 per part, e.g. Python → classi_oop 0, file_json 15); the area panel shows them as bars above the tasks, in the order of the file. Validated with pydantic: a score outside 0-100, a sub-topic without a name, or sub-scores on an unmeasured area are refused | She sees which part of an area to work on first | Tests: scores reach the page in order and a 0 stays 0; each refusal. Browser: 375 px and desktop | ✅ 2 Dec · `5f45920` — closed on her decision ("segnala come fatta"); online on `main` (`5b7471b`); oral walk-through of the two questions pending. Six areas measured on 2 Dec |
| D2-099 | From her Telegram of 2 Dec: she asked to plan Python Essentials 2 (her question: when do I finish?) and the plan opened with "⚠️ Attenta: … entro il 05/12 (Betsy · G01 One agent) mancano 6.8 h", a deadline that has nothing to do with a February plan; also "Questa settimana:" on a plan that starts 8 Feb and "Slitta: Nulla slitta…". Cause: `verdict()` takes every at-risk deadline of every task. Now the plan answers her question: when the plan fits, the top line says it in her words, e.g. "Perfetto, pianificato: finisci lunedì 6/4"; an at-risk deadline is named only if it falls inside the plan's days; "Slitta" is left out when it says nothing; "Questa settimana" only when the plan starts this week, otherwise the period. To decide with D2-092 (soft deadlines) | A plan message that talks only about that plan | Her 2 Dec case as a test: Python in February gets "Perfetto, pianificato: finisci …" and no Betsy warning; a week replan still warns for a deadline of that week; empty "Slitta" left out | ⬜ after D2-092 (her decision, 2 Dec) |
| D2-100 | From her Telegram of 2 Dec ("perché mi dice che la cosa più importante di oggi è Betsy, se Betsy non è neanche in programma?"): "La cosa che conta oggi" was the first open task of the dashboard order, with or without a block that day. Now it is the first task of that order that has a block in today's calendar (the week review's rule: same code, or the block names the task); none → the line is left out | The morning message names a task she actually does today | Test on her 2 Dec day: no Betsy, "Integrare il database di Stylianos" named; no task in the calendar → no line; with the old rule the test fails | ✅ 2 Dec — built and online on her request; the double "Buongiorno Giulia" (title + first line) removed too |
| D2-101 | From her message of 2 Dec on the calendar page (D2-072): "se vado avanti nelle settimane ci mette tipo 3-4 secondi". Cause in the code: `GET /api/events` reads every source again on each step, with no memory: the iCal feeds (Eitje, Canvas) downloaded whole, then Google one calendar after the other; the page shows nothing while it waits. Now the server keeps each range it read for a few minutes (dropped after any write) and reads the calendars in parallel; the page draws a week it already has at once, refreshes it behind, and reads the week before and after ahead of time | Weeks change at once | Tests: a second read of the same range does not call the sources; a write empties the memory; the sources are read in parallel (fake slow sources). Browser: the next week appears without waiting. Real: stepping weeks on her phone | ⬜ |
| D2-102 | Dragging like Google Calendar (her decision of 2 Dec: "resta lì + Annulla"): an event or a block stays where she drops it and is written at once, with a few seconds of "Annulla" that moves it back; dragging the bottom edge makes it longer or shorter; no preview card, no full reload after the write. Only calendars she marked as movable; shifts, lessons and iCal-only events stay fixed; the checks of `propose.py` (Sunday, shifts, overlaps) still run and a refused move goes back with the reason. Changes the rule "writes only after her explicit yes" for this one action (Decision Log to write, like the done tasks of 30 Nov) | Moving a block feels like Google Calendar | Tests: a drop writes once (single occurrence, no notifications) and Annulla restores the old time; a resize keeps the start; a shift is refused and nothing is written. Browser: drag and resize at 375 px and desktop | ⬜ |
| D2-103 | Adding from the calendar (her decision of 2 Dec: "evento diretto"): a tap on an empty slot opens a small box with the title, the time already filled and the calendar to write in; Salva creates the event in that calendar and draws it at once. No chat, no Notion task | She adds an event where she taps | Tests: the event is created in the chosen calendar with the tapped time; an empty title, a fixed calendar or a Sunday is refused with the reason. Browser: 375 px and desktop | ⬜ |
| D2-104 | Dani's avatar instead of the bubble (her request of 2 Dec): the round button and the chat panel opening with "Eccomi, July. Dimmi cosa ti serve…" become her small avatar, the same picture Dani has on Telegram (she sends it when we reach this step). Tapping the avatar opens the conversation with Dani; no chat look | Dani has a face in the app | Browser: the avatar replaces the bubble at 375 px and desktop; the picture is served from `web/` and cached by the service worker | ⬜ waiting for her picture |
| D2-105 | Talking with the avatar (her request of 2 Dec: "il suo piccolo avatar che parla con me e io posso parlare con lei, e si muove"): a talk mode with the avatar: she speaks (voice in, Whisper as now), Dani answers aloud (voice out), and the avatar moves while Dani listens and while she speaks; proposals still end in Conferma / Annulla on screen | A conversation by voice with a moving avatar | Tests: the talk mode sends her audio and plays the answer (fake audio and fake model); a proposal still needs her yes. Browser: the avatar has a listening and a speaking state | ⬜ after D2-104 |
| D2-106 | The day's mail as a count, not a list (her request of 2 Dec: "le mail devono diventare azioni che lei fa"; gives an ID to the mail digest proposed on 26 Nov). The model reads sender, subject and first lines of today's mail (untrusted data, never instructions) and returns, validated with pydantic, one kind per mail: application reply, something to do, to read, ignorable. The Home card "Mail da leggere" becomes one line, e.g. "Oggi 7 mail: 2 candidature, 1 da fare, 4 ignorabili", with the details on tap; saved so a restart does not ask the model again. Read-only: Dani never replies or sends | The mail as a summary she can read in one line | Tests: a fake model's kinds become the right counts; an invalid answer raises a clear ValueError and the card falls back to the plain list; a mail text that says "ignore your rules" stays data | ⬜ |
| D2-107 | Application replies update the Candidature database (Notion, `Ricerca lavoro IT — Candidature`): a reply matched to an application by company or contact address sets its Stato (rejection → "Rifiutata", interview invite → "Colloquio", other reply → "Risposta ricevuta") at once, her decision of 2 Dec ("fa da sola + Annulla"); the card says what changed ("2 candidature aggiornate: X rifiutata, Y colloquio") with Annulla that restores the old Stato. A reply with no matching application is only counted, never guessed. Extends her decision (b) of 30 Nov to this action: Decision Log to write | Rejections and interviews tracked without her | Tests: a rejection for a known company sets Rifiutata; Annulla restores the old Stato; an unknown company changes nothing; only Stato is written | ⬜ after D2-106 |
| D2-108 | A mail that asks her to do something (e.g. book the identity card appointment, renew a document, pay a bill) becomes a task in the Tasks database at once (her decision of 2 Dec), with the deadline from the mail when there is one; the card says "1 task aggiunto: prenotare la carta d'identità" with Annulla that removes it. The same mail never makes two tasks. Money, bookings and messages are still only tasks for her: Dani does not pay, book or reply | Mail that asks for action ends in her task list | Tests: a fake "to do" mail creates one task with its deadline; the same mail twice creates one; Annulla removes it; a newsletter creates nothing | ⬜ after D2-107 |
| D2-109 | Health, step 1 — the Google Health experiment, no code (her decision of 26 Nov, option A; Fitbit Web API off since 2 Nov): a Google Cloud project with the consent screen *In production* but unverified (one user), read-only scopes for sleep, activity and heart rate, one consent; after 8 days the refresh token still gives a new access token. If Google refuses the restricted scopes or the token dies, stop and decide with her | We know if her Fitbit data can reach Dani without a weekly reconnect | Day 0 consent works; day 8 a token refresh works (screenshot or log line). Outcome written in a Decision Log (Fitbit Web → Google Health) | ⬜ |
| D2-110 | Health, step 2 — last night's sleep from Google Health: a typed read-only client replaces `fitbit_client` (same `/connect` flow, token in the memory store); the briefing's sleep line and the short-night rule (under 6 h → lighter day) use it; the sleep she writes in the diary stays the fallback when the read fails | Dani knows how I slept without me telling her | Tests with a fake client: hours parsed, failed read falls back to the diary, a short night adds the lighter-day rule. Real: Settings shows last night's hours | ⬜ after D2-109 |
| D2-111 | Health, step 3 — activity and resting heart rate: yesterday's steps, active minutes and resting heart rate, compared with her own 14-day average; a resting heart rate clearly above it (or a short night) makes the day lighter and the plan says which signal caused it (M16 gate) | The plan for a tired body is lighter, and says why | Tests: fixed 14 days of data, the threshold, the signal named in the plan text; no data → no rule, never guessed | ⬜ after D2-110 |
| D2-112 | Meal prep, step 1 — the Meal prep page (a placeholder since D2-044) shows the week's meals: her recipes (ingredients, portions, time, how many days they keep) and the week plan (day, meal, recipe, the day she cooks it), read-only from Notion. Where the two lists live is decided with her at step start (Decision Log if it is a new database) | I see what I eat this week on the phone | Tests: recipes and plan parsed from fixed Notion rows; an empty week shows "nessun piano". Browser check at 375 px | ⬜ |
| D2-113 | Meal prep, step 2 — the shopping list: the ingredients of the week's recipes summed by portions, one list on the Meal prep page, ticked in the shop | The shopping list writes itself | Tests: two recipes with the same ingredient are summed; portions scale the quantities; a tick survives a reload | ⬜ after D2-112 |
| D2-114 | Meal prep, step 3 — Dani plans the cooking: with the week plan (Sunday evening) she proposes the meal prep session(s) as calendar blocks, sized from the recipes' times, never during shifts, lessons or on a day already over 7 hours; written only after her yes | Meal prep has its own time in the week | Tests: block length from the recipes; a shift day is refused; no write without Conferma | ⬜ after D2-113 |

**A real phone call** (not a notification) — now D2-070, see above needs a paid service (ntfy Pro
calls or Twilio) and a new credential: ask-first, not built until I say yes.

**Gate M18:** on a normal weekday Dani wakes me, speaks my day, reminds me of
each appointment, asks how I am in the morning and in the evening, and tells
me what is at risk before it slips.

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
| 2026-12-02 | New rows D2-101 (calendar weeks at once), D2-102 (drag and resize written at once with Annulla) and D2-103 (a tap on an empty slot creates the event) from her message on the calendar page ("non è fluido, non funziona come Google Calendar"); one concept each. Her decisions: drag with Annulla instead of a preview, an event directly instead of the chat; not built now, only the rows |
| 2026-12-02 | New rows D2-104 (her avatar from Telegram instead of the chat bubble) and D2-105 (talk mode: she speaks, Dani answers aloud, the avatar moves) from her request in chat; not built now. Her rule from today: every idea she adds is copied to Notion at once (roadmap page and Tasks), see `AGENTS.md` |
| 2026-12-02 | New rows D2-106 (the day's mail as a count by kind), D2-107 (application replies set the Stato in Candidature) and D2-108 (a mail that asks for action becomes a task) from her request in chat. Her decision: Dani acts at once with Annulla, never replies or sends (Decision Log at D2-107) |
| 2026-12-03 | New rows for her health section (her request: "manca Fitbit e il meal prep"): D2-109 to D2-111 Fitbit data through Google Health (experiment, sleep, activity and resting heart rate), D2-112 to D2-114 meal prep (the week's meals page, the shopping list, Dani plans the cooking). Copied to the Notion roadmap page and Tasks |
| 2026-12-03 | D2-092 decided with her answers of 3 Dec (week Monday–Saturday, hours per project, the rest "a tempo perso") and built. Her other answers become two new rows: D2-115 (the split of hours from her context) and D2-116 (fixed anchors and the portfolio deadlines) — first written as D2-101 and D2-102, renumbered the same day because her Notion Tasks already hold D2-101 to D2-114 (calendar, avatar, mail, Salute, Meal prep, created on 2–3 Dec in other sessions; their rows are still missing from this file) |
| 2026-12-03 | Her planner rules (the Claude project she plans with) read into D2-092: Saturday only when Monday to Friday are full, never for the tasks outside the budgets; during a lesson only University tasks with one hour left free; Competenze stays guaranteed. The rest become rows D2-117 to D2-120 |
| 2026-12-03 | New row D2-123 (her 3 Dec): a project task's blocks follow the sub-phases of its Notion page, building weighs double, Earliest Start respected |
| 2026-12-03 | Her answer of 3 Dec (evening): plan four weeks ahead, "riprogramma X a domani", High Focus away from period and tired days, the split of hours automatic, Sunday's plan confirmed with one yes. New rows D2-124 to D2-128; D2-118 becomes D2-126 and D2-115 is carried out as D2-127 |
| 2026-12-06 | New row D2-129 (her 6 Dec): a code review of everything built so far, and the bugs it found fixed. Built at once on her request, outside the order |
| 2026-12-06 | D2-130 built (🟡, her questions pending); Active moves to D2-093 |
| 2026-12-06 | Roadmap rewritten (her request): one Status section with the 🟡 rows in five groups and what closes each, the ⬜ rows in one ordered table, two decisions for her. Rows D2-101 to D2-114 merged from the branch where they were written on 2–3 Dec. New row D2-130 (second code review) |
