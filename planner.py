"""Place study blocks for the open tasks into the free time of the week.

A deterministic Python function, not the LLM (Decision Log 2026-11-05): the
same tasks and the same events always give the same plan, so it can be tested
and explained line by line. The rules it applies are Giulia's, written as
constants at the top so they are visible and changeable in one place:

  - no study on Sunday;
  - study starts at DAY_START (10:00, her 3 Dec: "difficilmente riesco ad
    iniziare prima delle 10"): the morning routine, the gym and the
    commute end around then, whether or not they are in the calendar;
  - study ends at END_HOUR (20:00) — but at SHIFT_END_HOUR (16:00) on a day
    with a restaurant shift (an event in a work calendar, see WORK_CALENDAR_WORDS),
    because from 16:00 she gets ready for the 17:00 shift;
  - at most MAX_MINUTES_PER_DAY of study per day;
  - a block is never shorter than MIN_BLOCK_MINUTES;
  - timed calendar events block the time they occupy; all-day events do not.

Tasks are taken in the order given (the verified priority when there is one)
and each is placed whole in the first free slot that fits. A task that fits
nowhere in the week stays in ``unplaced``: it is reported, never squeezed in.
"""

from datetime import date, datetime, time, timedelta

from typing import Optional

from pydantic import BaseModel

from models import AMSTERDAM, Event
from week_review import covers

DAY_START = time(10, 0)
END_HOUR = 20
SHIFT_END_HOUR = 16
# A day is a shift day when any of its events is in a calendar whose name
# contains one of these words (her Eitje shifts live in "lavoro").
WORK_CALENDAR_WORDS = ("lavoro", "eitje", "turno")
MAX_MINUTES_PER_DAY = 7 * 60
QUARTER = 15
# D2-126, her planner rules: on a light day (the period, the days before it, a day
# she said "sono stanca") no High Focus block, and the day keeps a free margin.
HIGH_FOCUS = "high focus"
LIGHT_DAY_MARGIN = 2 * 60
MIN_BLOCK_MINUTES = 30
DEFAULT_TASK_MINUTES = 60
SUNDAY = 6  # datetime.weekday(): Monday is 0


class StudyBlock(BaseModel):
    """One planned block: which task, from when to when. ``step`` is the
    sub-phase of the task it is for and ``goal`` the task's "Obiettivo"
    (D2-123), when its Notion page has them."""

    task_id: str
    title: str
    start: datetime
    end: datetime
    step: Optional[str] = None
    goal: Optional[str] = None


def is_work_event(event):
    """True when the event sits in a work calendar (a restaurant shift)."""
    name = event.calendar.casefold()
    return any(word in name for word in WORK_CALENDAR_WORDS)


def on_quarter(moment):
    """The first quarter of an hour at or after ``moment`` (14:36 → 14:45)."""
    moment = moment.replace(second=0, microsecond=0)
    return moment + timedelta(minutes=-moment.minute % QUARTER)


def free_slots(day, events):
    """Return the free (start, end) pairs of ``day`` inside the study window.

    The window is DAY_START to END_HOUR — to SHIFT_END_HOUR when one of the
    day's events is a shift (is_work_event), even if the shift itself starts
    after the window. Only timed events of that day block time; all-day events
    are skipped. The events may overlap each other or spill over the window
    edges: we clip them to the window and walk through them in start order, so
    a gap shorter than MIN_BLOCK_MINUTES is never offered. Sunday has no slots
    at all.
    """
    if day.weekday() == SUNDAY:
        return []
    end_hour = SHIFT_END_HOUR if any(is_work_event(event) for event in events) else END_HOUR
    window_start = datetime.combine(day, DAY_START, tzinfo=AMSTERDAM)
    window_end = datetime.combine(day, time(end_hour), tzinfo=AMSTERDAM)
    busy = sorted(
        (max(event.start, window_start), min(event.end, window_end))
        for event in events
        if not event.all_day and event.start < window_end and event.end > window_start
    )
    slots = []
    cursor = window_start
    for start, end in busy:
        if start - cursor >= timedelta(minutes=MIN_BLOCK_MINUTES):
            slots.append((cursor, start))
        # Her 6 Dec screenshot: after an event ending at 14:36 the next block starts at 14:45.
        cursor = max(cursor, on_quarter(end))
    if window_end - cursor >= timedelta(minutes=MIN_BLOCK_MINUTES):
        slots.append((cursor, window_end))
    return slots


def plan_study_blocks(tasks, events, days):
    """Place each task, in the given order, in the first free slot that fits.

    ``days`` is the ordered list of dates to plan. Each day gives at most
    MAX_MINUTES_PER_DAY; a task without an estimate counts DEFAULT_TASK_MINUTES.
    Returns {"blocks": [StudyBlock...], "unplaced": [Task...]}.
    """
    slots_by_day = {day: free_slots(day, [e for e in events if e.start.date() == day]) for day in days}
    used_by_day = {day: 0 for day in days}
    blocks = []
    unplaced = []
    for task in tasks:
        minutes = task.duration_minutes or DEFAULT_TASK_MINUTES
        needed = timedelta(minutes=minutes)
        placed = False
        for day in days:
            if used_by_day[day] + minutes > MAX_MINUTES_PER_DAY:
                continue
            for index, (start, end) in enumerate(slots_by_day[day]):
                if end - start < needed:
                    continue
                block_end = start + needed
                blocks.append(StudyBlock(task_id=task.id, title=task.title, start=start, end=block_end))
                used_by_day[day] += minutes
                # What is left of the slot stays available (if still long enough).
                remaining = (block_end, end)
                if end - block_end >= timedelta(minutes=MIN_BLOCK_MINUTES):
                    slots_by_day[day][index] = remaining
                else:
                    del slots_by_day[day][index]
                placed = True
                break
            if placed:
                break
        if not placed:
            unplaced.append(task)
    return {"blocks": blocks, "unplaced": unplaced}


# --- the week by project budgets (D2-092) -------------------------------------
#
# Her answer of 3 Dec: a week is Monday to Saturday, and her big projects get
# hours, not one block each. Competenze needs at least 7 hours (the Python
# course); Betsy and AMEXIO get 6 each, and they are the ones lowered when the
# week is short. The order is the order of allocation: the first project gets
# the first pick of the free time. Hours already in the calendar for a project
# (a Python lesson, an accepted Betsy block) count toward its budget. During a
# lesson only University tasks, with one hour left free; Saturday only when
# the week needs it. Tasks of
# no project (Dani, Salute, Meal prep…) are the last thing: they only get the
# time left when the projects have no open work at all.
DEFAULT_BUDGETS = (("Competenze", 7), ("AMEXIO", 6), ("Betsy", 6))
# A task or an event belongs to a project when its title contains one of these
# words (case does not matter). The first matching project wins.
PROJECT_WORDS = {
    "Competenze": ("competenze", "python"),
    "AMEXIO": ("amexio",),
    "Betsy": ("betsy",),
}
PROJECT_BLOCK_MINUTES = 120
MIN_PROJECT_BLOCK_MINUTES = 60
SATURDAY = 5
# Fixed weekly meetings that work is brought to (D2-116, her 3 Dec): "Rud ce
# l'ho sempre il martedì, circa 13:30, alle 14:15 sono libera, fino al 15
# gennaio" — there she brings Betsy's material. The time is busy, and on the
# days before it (and that morning) Betsy takes the first turn of the day.
WEEKLY_ANCHORS = (
    {"title": "Rud · Betsy", "project": "Betsy", "weekday": 1,
     "start": time(13, 30), "end": time(14, 15), "until": date(2027, 1, 15)},
)
LESSON_CALENDAR_WORDS = ("univ", "fontys")
LESSON_MAX_MINUTES = 6 * 60
LESSON_FREE_MINUTES = 60
LESSON_AREAS = ("university",)  # the Notion Area of the tasks allowed during a lesson


def is_lesson(event):
    """A lesson in her university calendar. Her planner rules (3 Dec): during
    a lesson she works only on University tasks (AMEXIO, Betsy; never MG or
    Heemia) and keeps at least LESSON_FREE_MINUTES free for reviews and
    feedback (3 h of lesson → at most 2 h of task). A university event longer
    than LESSON_MAX_MINUTES is a day out (Utrecht, 09:00–20:15), not a lesson,
    and stays busy."""
    name = event.calendar.casefold()
    long = event.end - event.start > timedelta(minutes=LESSON_MAX_MINUTES)
    return any(word in name for word in LESSON_CALENDAR_WORDS) and not event.all_day and not long


def anchor_events(days, anchors=WEEKLY_ANCHORS):
    """The weekly anchors that fall on ``days``, as busy events."""
    return [
        Event(calendar="ancora", title=anchor["title"],
              start=datetime.combine(day, anchor["start"], tzinfo=AMSTERDAM),
              end=datetime.combine(day, anchor["end"], tzinfo=AMSTERDAM))
        for day in days for anchor in anchors
        if day.weekday() == anchor["weekday"] and day <= anchor["until"]
    ]


def _turns(budgets, day, anchors):
    """The projects in the order they take turns on ``day``: a project with an
    anchor later this week (or today) goes first, so its work is ready."""
    ahead = {anchor["project"] for anchor in anchors
             if anchor["weekday"] >= day.weekday()
             and day + timedelta(days=anchor["weekday"] - day.weekday()) <= anchor["until"]}
    return sorted(budgets, key=lambda budget: budget[0] not in ahead)


def project_of(title):
    """The project a task or event title belongs to, or None."""
    text = title.casefold()
    for project, words in PROJECT_WORDS.items():
        if any(word in text for word in words):
            return project
    return None


# Her 3 Dec: "se guardo da qui a 3 settimane devo avere già l'idea dei blocchi"
# (D2-124): this week and the three after.
HORIZON_WEEKS = 4


def planning_days(today, weeks=None):
    """Monday to Saturday of this week from today on, then of the following
    weeks: ``weeks`` weeks in all."""
    weeks = HORIZON_WEEKS if weeks is None else weeks
    monday = today - timedelta(days=today.weekday())
    week = [monday + timedelta(days=n) for n in range(SATURDAY + 1)]
    return [day + timedelta(days=7 * n) for n in range(weeks) for day in week if day + timedelta(days=7 * n) >= today]


def minutes_in_calendar(events, project, week_monday):
    """Minutes of timed events of ``project`` in the week starting ``week_monday``."""
    week_end = week_monday + timedelta(days=7)
    return sum(
        int((event.end - event.start).total_seconds() // 60)
        for event in events
        if not event.all_day
        and week_monday <= event.start.date() < week_end
        and project_of(event.title) == project
    )


def lesson_slots(day, events):
    """The parts of the day's lessons she may work in: each lesson without its
    last LESSON_FREE_MINUTES, inside the day's free time (free_slots without
    the lessons), so a lesson never opens time the day rules close."""
    others = [event for event in events if not is_lesson(event)]
    usable = [(event.start, event.end - timedelta(minutes=LESSON_FREE_MINUTES))
              for event in events if is_lesson(event)]
    parts = []
    for free_start, free_end in free_slots(day, others):
        for start, end in usable:
            start, end = max(start, free_start), min(end, free_end)
            if end - start >= timedelta(minutes=MIN_BLOCK_MINUTES):
                parts.append((start, end))
    return sorted(parts)


def _in_lesson_allowed(task):
    return (task.area or "").casefold() in LESSON_AREAS


def _take_earliest(slot_lists, wanted, minimum):
    """Like _take, over several slot lists: the earliest slot of any list."""
    best = None
    for slots in slot_lists:
        for start, end in slots:
            if end - start >= timedelta(minutes=minimum) and (best is None or start < best[1]):
                best = (slots, start)
                break
    return _take(best[0], wanted, minimum) if best else None


def _take(slots, wanted, minimum):
    """Cut the first slot of a day that holds at least ``minimum`` minutes:
    as much of ``wanted`` as fits. Returns (start, end) or None."""
    for index, (start, end) in enumerate(slots):
        length = int((end - start).total_seconds() // 60)
        if length < minimum:
            continue
        taken = min(wanted, length)
        if taken // QUARTER * QUARTER >= max(minimum, QUARTER):
            taken = taken // QUARTER * QUARTER  # a block ends on a quarter of an hour too
        block_end = start + timedelta(minutes=taken)
        if end - block_end >= timedelta(minutes=MIN_BLOCK_MINUTES):
            slots[index] = (block_end, end)
        else:
            del slots[index]
        return start, block_end
    return None


BUILD_WORDS = ("build", "test", "gate", "implement", "costru", "integr", "deploy")
BUILD_WEIGHT = 2  # her 3 Dec: "sicuramente ci metterò più tempo a costruire che a studiare"


def step_weight(text):
    """A building step weighs BUILD_WEIGHT, a study step 1."""
    return BUILD_WEIGHT if any(word in text.casefold() for word in BUILD_WORDS) else 1


def _still_to_plan(tasks, week_events, ratio=1.0):
    """[task, minutes left or None, step or None] for the work of a project
    that the week's calendar does not already hold (her 3 Dec: "AMEXIO a
    lezione · BE-17b" on Monday is BE-17b, do not plan it again). A task with
    an estimate keeps what the calendar does not cover; one without an
    estimate is planned only if no event of the week names it (same code, or
    its title). An estimate is first multiplied by ``ratio``, how much longer
    (or shorter) her tasks of this project really take (D2-122).

    D2-123: a task whose page has sub-phases (to-dos) becomes one entry per
    open sub-phase, in order; its estimate is shared among all its
    sub-phases by weight (building counts double), so the open ones keep
    their share and what the calendar covers is taken from the first ones."""
    left = []
    for task in tasks:
        covering = [event for event in week_events if covers(event, task)]
        open_steps = [step for step in task.steps if not step.done]
        if task.duration_minutes is None:
            if not covering:
                left.append([task, None, open_steps[0].text if open_steps else None])
            continue
        done = sum(int((event.end - event.start).total_seconds() // 60) for event in covering)
        estimate = round(task.duration_minutes * ratio)
        if not open_steps:
            if estimate - done > 0:
                left.append([task, estimate - done, None])
            continue
        total = sum(step_weight(step.text) for step in task.steps)
        mine = []
        for step in open_steps:
            # In quarters of an hour (her 6 Dec screenshot: 13:00–14:36 is not a time she plans with).
            share = max(QUARTER, round(estimate * step_weight(step.text) / total / QUARTER) * QUARTER)
            taken = min(done, share)
            done -= taken
            if share - taken > 0:
                mine.append([task, share - taken, step.text, []])
        left += _join_short(mine)
    return left


def _join_short(entries):
    """Sub-phases with less than an hour left are joined to the next one (the
    last to the one before), so a block is never a 30-minute scrap (her 6 Dec
    screenshot: G01 "— 5" 12:00–12:30 and "— 6" 14:00–14:30). The joined
    entry keeps the first step as its ``step`` and lists the others after it."""
    joined = []
    for entry in entries:
        if joined and joined[-1][1] < MIN_PROJECT_BLOCK_MINUTES:
            joined[-1][1] += entry[1]
            joined[-1][3] += [entry[2]]
        else:
            joined.append(entry)
    if len(joined) > 1 and joined[-1][1] < MIN_PROJECT_BLOCK_MINUTES:
        last = joined.pop()
        joined[-1][1] += last[1]
        joined[-1][3] += [last[2]] + last[3]
    return joined


STEP_TITLE_CHARS = 60


def _block_title(entry):
    """"Betsy · G02 MCP + RAG — Studio: host, client e server MCP…" (D2-123)."""
    task, _, step = entry[:3]
    if not step:
        return task.title
    step = " + ".join([step] + list(entry[3] if len(entry) > 3 else []))
    step = step if len(step) <= STEP_TITLE_CHARS else step[:STEP_TITLE_CHARS - 1].rstrip() + "…"
    return f"{task.title} — {step}"


def _light_ok(task, light):
    """On a light day a High Focus task moves to another day (her 3 Dec)."""
    return not light or (task.energy or "").casefold() != HIGH_FOCUS


def _task_for(queue, day, light=False):
    """The first task of the queue still due on ``day`` (her 3 Dec: G01 is due
    Saturday 5, next week is G02). When every task is past its deadline, the
    first one: late work still has to be done. A task whose Notion "Earliest
    Start" is after ``day`` cannot be started yet (D2-123), and neither can
    the tasks after it ("si anticipa, mai si salta un passo"; D2-125: Betsy
    moved to tomorrow does not let the next Betsy task start today): None
    when no task of the project can."""
    startable = []
    for entry in queue:
        if (entry[0].earliest_start is not None and entry[0].earliest_start > day) or not _light_ok(entry[0], light):
            break
        startable.append(entry)
    for entry in startable:
        if entry[0].deadline is None or entry[0].deadline >= day:
            return entry
    return startable[0] if startable else None


def plan_week(tasks, events, today, budgets=DEFAULT_BUDGETS, keep_working=True, anchors=None, ratios=None,
              weeks=None, light_days=frozenset(), week_budgets=None):
    """Plan this week (from today) and the following ones (``weeks`` in all),
    Monday to Saturday. The work goes on from one week to the next (D2-124):
    what a week's blocks cover is not planned again the week after, so the
    sub-phases follow each other over the weeks.

    ``tasks`` come in priority order; ``events`` cover both weeks, past days of
    this week included (they count toward the budgets). For each week, each
    project with open tasks gets blocks of up to PROJECT_BLOCK_MINUTES (at
    least MIN_PROJECT_BLOCK_MINUTES) until its budget is met. The days are
    filled in order, one before the next (Saturday last, so it is used only
    when Monday to Friday are full), the projects taking turns inside a day;
    a University task may also go into a lesson (lesson_slots). A block carries the project's first task still
    due that day and not already in the week's calendar; a task with an
    estimate gives way to the next one once its estimate is covered.
    Then the rest of Monday to Friday goes to the projects too, as long as
    they have open work: the budgets are a floor, not a ceiling
    (``keep_working=False`` stops at the floor, for the tests of that phase). Only then
    the tasks of no project (Dani, Salute, Meal prep…: "l'ultima cosa") get
    one block each in what is left, never on Saturday and never in a lesson.
    Returns {"blocks", "unplaced", "short"}: ``short`` lists the budgets that
    did not fit, as {"week", "project", "minutes"}.
    """
    days = planning_days(today, weeks)

    def day_cap(day):
        return MAX_MINUTES_PER_DAY - (LIGHT_DAY_MARGIN if day in light_days else 0)

    anchors = WEEKLY_ANCHORS if anchors is None else anchors
    events = list(events) + anchor_events(days, anchors)
    of_day = {day: [e for e in events if e.start.date() == day] for day in days}
    slots = {day: free_slots(day, of_day[day]) for day in days}  # lessons are busy here
    in_lessons = {day: lesson_slots(day, of_day[day]) for day in days}
    used = {day: 0 for day in days}
    blocks, short = [], []
    by_project = {project: [] for project, _ in budgets}
    others = []
    for task in tasks:
        project = project_of(task.title)
        (by_project[project] if project in by_project else others).append(task)
    # Her planner rules (D2-117): inside a project the steps go in roadmap
    # order, Notion "Ordine" — "si anticipa, mai si salta un passo". Tasks
    # without an Ordine follow, in the priority order they came in.
    for project in by_project:
        by_project[project].sort(key=lambda task: (task.order is None, task.order or 0))

    # The work still to do, once for the whole horizon (D2-124): what the calendar
    # already holds is taken out, then each week's blocks consume the same entries.
    timed = [event for event in events if not event.all_day]
    work = {project: _still_to_plan(by_project[project], timed, (ratios or {}).get(project, 1.0))
            for project, _ in budgets}
    mondays = sorted({day - timedelta(days=day.weekday()) for day in days})
    for monday in mondays:
        week_days = [day for day in days if day - timedelta(days=day.weekday()) == monday]
        week_events = [event for event in events if not event.all_day
                       and monday <= event.start.date() < monday + timedelta(days=7)]
        # D2-127: the week's own split, when the model chose one for it; else the defaults.
        hours_of = dict((week_budgets or {}).get(monday, budgets))
        need = {project: int(hours_of.get(project, hours) * 60) - minutes_in_calendar(events, project, monday)
                for project, hours in budgets}
        # A task without an estimate never runs out: it is planned in every week whose
        # calendar does not already name it.
        queue = {project: [entry for entry in work[project]
                           if entry[1] is not None or not any(covers(event, entry[0]) for event in week_events)]
                 for project, _ in budgets}
        def fill(fill_days, need):
            # Day by day: a day is filled before the next one is used (her 3 Dec:
            # "finire mercoledì alle 16:45 e Betsy venerdì è insensato"). Inside a
            # day the projects take turns, one block each per round.
            for day in fill_days:
                placed_something = True
                while placed_something:
                    placed_something = False
                    for project, _ in _turns(budgets, day, anchors):
                        # Less than a short block left: the budget is met (no 30-minute scraps).
                        if need[project] < MIN_PROJECT_BLOCK_MINUTES or not queue[project]:
                            continue
                        room = day_cap(day) - used[day]
                        if min(need[project], room) < MIN_PROJECT_BLOCK_MINUTES:
                            continue
                        entry = _task_for(queue[project], day, day in light_days)
                        if entry is None:
                            continue
                        # Never longer than what is left of the task's estimate.
                        left = entry[1] if entry[1] is not None else PROJECT_BLOCK_MINUTES
                        wanted = min(PROJECT_BLOCK_MINUTES, need[project], room, left)
                        # No scrap of a step under an hour (D2-123): 144 minutes become two
                        # blocks of 72, not 120 + 24; 72 minutes that do not fit in what is
                        # left of the day go whole to the next day, not 60 + 12.
                        if entry[1] is not None and 0 < left - wanted < MIN_PROJECT_BLOCK_MINUTES:
                            if left // 2 >= MIN_PROJECT_BLOCK_MINUTES:
                                wanted = min(wanted, left // 2 // QUARTER * QUARTER or left // 2)
                            elif room < left:
                                continue
                        minimum = min(MIN_PROJECT_BLOCK_MINUTES, wanted)
                        lists = [slots[day], in_lessons[day]] if _in_lesson_allowed(entry[0]) else [slots[day]]
                        cut = _take_earliest(lists, wanted, minimum)
                        if cut is None:
                            continue
                        minutes = int((cut[1] - cut[0]).total_seconds() // 60)
                        blocks.append(StudyBlock(task_id=entry[0].id, title=_block_title(entry), start=cut[0],
                                                 end=cut[1], step=entry[2], goal=entry[0].goal))
                        used[day] += minutes
                        need[project] -= minutes
                        if entry[1] is not None:
                            entry[1] -= minutes
                            if entry[1] <= 0:  # its estimate is covered: the next task of the project
                                queue[project].remove(entry)
                                work[project].remove(entry)
                        placed_something = True

        # First the guaranteed hours of each project (Saturday too, if needed).
        fill(week_days, need)
        for project, _ in budgets:
            if need[project] >= MIN_PROJECT_BLOCK_MINUTES and queue[project]:
                short.append({"week": monday, "project": project, "minutes": need[project]})
        # Then, her 3 Dec: "se ho del tempo libero vado avanti a lavorare su
        # competenze, Betsy e AMEXIO". The rest of Monday to Friday goes to the
        # projects as long as they have open work; Saturday stays free.
        if keep_working:
            fill([day for day in week_days if day.weekday() != SATURDAY],
                 {project: float("inf") for project, _ in budgets})

    unplaced = []
    for task in others:
        minutes = task.duration_minutes or DEFAULT_TASK_MINUTES
        # "A tempo perso" never takes her Saturday (her rules: Saturday free
        # if possible; only the project budgets may need it).
        # Not before its Earliest Start or the day she moved it to (D2-123, D2-125).
        for day in (day for day in days if day.weekday() != SATURDAY
                    and (task.earliest_start is None or day >= task.earliest_start)):
            if used[day] + minutes > day_cap(day) or not _light_ok(task, day in light_days):
                continue
            cut = _take(slots[day], minutes, minutes)
            if cut is not None:
                blocks.append(StudyBlock(task_id=task.id, title=task.title, start=cut[0], end=cut[1]))
                used[day] += minutes
                break
        else:
            unplaced.append(task)
    blocks.sort(key=lambda block: block.start)
    return {"blocks": blocks, "unplaced": unplaced, "short": short}
