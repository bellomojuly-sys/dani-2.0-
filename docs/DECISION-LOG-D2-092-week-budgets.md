# [DL] How does the planner turn my priorities into a week?
Date: 2026-12-03 · Microphase: D2-092 · Study objective: — (personal project, no study objective)

**Context** — On 3 Dec my priorities were right (Betsy G01, the competence
measurement, AMEXIO BE-17b, Betsy G02…), but next week, which has a lot of free
time, showed only Dani, Salute and Meal prep blocks. The planner gave every task
one block (60 minutes without an estimate) in the first free hole of the next 7
days, starting from today. So the priorities took Thursday to Saturday, one hour
each, and next week got the leftovers at the bottom of the list. No AMEXIO task
has an estimate, so AMEXIO could never get more than an hour per task.

**Options**
1. *Keep one block per task, add estimates in Notion.* No code change, but I
   would have to estimate every task, and the deadlines are provisional anyway.
   It still plans "the next 7 days", not my week.
2. *Let the model place every block* (as the chat planner `propose_plan` does).
   Flexible, but not the same plan twice, harder to test, and it costs tokens on
   every refresh of the dashboard.
3. *Hours per project, placed by deterministic code* (chosen). A week is Monday
   to Saturday; each big project has weekly hours; the hours already in my
   calendar count; the other tasks get only what is left.

**Decision** — Option 3. `planner.plan_week`: this week from today and next week,
Monday to Saturday. Budgets in allocation order: Competenze 7 h (at least: the
Python course), AMEXIO 6 h, Betsy 6 h. When the week is short, Betsy and AMEXIO
are the ones that get less. A project is recognised by words in the title
(`competenze`/`python`, `amexio`, `betsy`). Blocks are up to 2 h (spread over the days at first; filled day by day since
her second look, below). The tasks of no project
(Dani, Salute, Meal prep…) are "a tempo perso": one block each, only in the time
left. What does not fit is reported, never squeezed in.

**Why** — It is how I think about my week (my answer of 3 Dec: "Betsy 6 ore,
Amexio 6, competenze almeno 7"). It stays deterministic like the planner of
5 Nov: same tasks and calendar, same plan, testable line by line. My real week of
7–12 Dec is a test: 6 h of Betsy, 6 h of AMEXIO, no extra Competenze block
because the Python lessons already make 7 h.

**Consequences** — The calendar read now starts on this week's Monday (the past
days count toward the budgets, they are not shown). A task without an estimate
keeps getting its project's blocks until I tick it. Rejecting a block still
rejects the whole task. The fixed split is a first step: the split by context
("review on the 14th → AMEXIO 10 h, Betsy 4 h") is D2-115, the fixed meetings
(Rud on Tuesday) and the portfolio reviews are D2-116. A task whose title names
no project is never planned as a project, so the keywords must match my titles.

**Fixed after her first look (3 Dec, 16:14)** — A block carries the first task
of its project still due that day (G01, due 5 Dec, is not planned next week:
G02 is); when every task of a project is late, the first one is still planned.
A task the week's calendar already names (same code, or its title) is not
planned again; with an estimate, only what the calendar does not cover. Less
than an hour left of a budget gives no block. This uses one deadline, the
task's own, only to pick which task of a project a block is for: it raises no
"a rischio" alarm, so the soft deadlines of D2-116 are not contradicted.

**Changed after her second look (3 Dec, evening)** — The spreading was my
choice, not hers: Betsy went on Wednesday and Friday and Wednesday ended at
16:45, "insensato". Now the days are filled in order, one before the next, the
projects taking turns inside a day. And a lesson of her university calendar is
not busy time: she works during it (reviews and feedback sessions aside). A
university event longer than 6 hours (the Utrecht day, 09:00–20:15) is a day
out and stays busy.

**Her planner rules (3 Dec, evening)** — She shared the rules of the Claude
project she plans with. Two of them correct the hour before: during a lesson only
University tasks (Notion Area "University": AMEXIO, Betsy; never MG or Heemia),
and the last hour of the lesson stays free for reviews and feedback; Saturday is
used only when Monday to Friday are full ("se riusciamo a tenerlo libero meglio,
se c'è da lavorare si lavora"), and never by the tasks outside the budgets. Her
rule "rotazione alla pari" gave way to her own answer: Competenze stays
guaranteed.

**The budgets are a floor (3 Dec, evening)** — "I blocchi di Dani sono l'ultima
cosa: se ho del tempo libero, dalle 10 alle 20, vado avanti a lavorare su
competenze, Betsy e AMEXIO". After the guaranteed hours, the rest of Monday to
Friday goes on to the three projects while they have open work; Saturday stays
free for that extra. A task whose estimate is covered counts as done, so a
project can run out of work; only then do the other tasks get time. A task
without an estimate never runs out: with those, the other tasks get nothing,
which is what she asked.

**Her answer of 3 Dec, late evening (D2-124 to D2-128)** — "La deve fare in
automatico": the split of hours is not proposed to her for a yes, the model
chooses it for each week and code only checks it (D2-127; the other option, a
weekly question, was her "no"). She wants four weeks already planned (D2-124),
so the planner keeps one queue of work for the whole horizon: a step planned
in week 1 is not planned again in week 2. "Riprogrammala a domani" moves a
task with a "not before" day and removes its future study blocks with the
same yes (D2-125); a task that cannot start yet holds back the tasks after it
in its project, so moving G02 never lets G03 start first. High Focus moves
away from the period, the days before it and a tired day, with two hours of
margin (D2-126): her "le spostiamo a un altro giorno". The calendar is written
only with her one yes on Sunday's plan (D2-128), never by the planner alone.

**Evidence** — `test_planner.py` (D2-092 section, her week of 7 Dec),
`test_live.py::test_the_state_plans_by_budget_and_this_mondays_hours_count`;
three deliberate breaks (calendar hours ignored, no projects, a project filling
one day) each make tests fail.
