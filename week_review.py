"""D2-080: the week review — what changed, found by code, before Dani replans.

Giulia, 30 Nov: after she closed G00 and the Betsy research, her calendar for
1–5 Dec was almost empty, and the week of 7 Dec still held AMEXIO blocks of
20 Oct (AX-068…073) that no longer matched her work. Dani did not notice. Now
code looks at the study calendar and her open tasks and finds:

  - old blocks: future study blocks whose task code (AX-068, G00, BE-17b...)
    is not in any open task — the task is Done or was replaced;
  - empty days: the next days (not Sunday) without any current study block;
  - unplanned tasks: open tasks due within two weeks (or overdue) with no
    future study block for them.

A pure function: the same calendar and tasks give the same review. The model
gets the review and proposes the week again; the old blocks are removed only
with her Conferma tutto (server.py).
"""

import re
from datetime import timedelta

STUDY_CALENDAR = "studio"
DAYS = 7  # empty days are looked for in the next week
HORIZON = 14  # old blocks and unplanned deadlines in the next two weeks
SUNDAY = 6
# A task code: AX-068, AMX-08, BE-17b, BT-008, G01, D2-074 (capitals, digits, an optional dash).
CODE = re.compile(r"\b[A-Z]{1,4}\d?-?\d{1,3}[a-z]?\b")
WEEKDAYS = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]


def codes(text):
    return set(CODE.findall(text))


def _covers(block, task):
    """A block is for a task when they share a code, or (no code) the block names the task."""
    task_codes = codes(task.title)
    if task_codes:
        return bool(task_codes & codes(block.title))
    name = " ".join(task.title.casefold().split())[:30]
    return name in " ".join(block.title.casefold().split())


def review_week(today, events, tasks):
    """{"old": [Event], "empty_days": [date], "unplanned": [Task]} from tomorrow on."""
    last = today + timedelta(days=HORIZON)
    blocks = sorted((event for event in events
                     if event.calendar.casefold() == STUDY_CALENDAR and not event.all_day
                     and today < event.start.date() <= last), key=lambda event: event.start)
    open_codes = set().union(*(codes(task.title) for task in tasks)) if tasks else set()
    old = [block for block in blocks if codes(block.title) and not codes(block.title) & open_codes]
    current = [block for block in blocks if block not in old]
    busy_days = {block.start.date() for block in current}
    empty_days = [today + timedelta(days=n) for n in range(1, DAYS + 1)
                  if (today + timedelta(days=n)).weekday() != SUNDAY and today + timedelta(days=n) not in busy_days]
    unplanned = [task for task in tasks
                 if task.deadline is not None and task.deadline <= last
                 and not any(_covers(block, task) for block in current)]
    return {"old": old, "empty_days": empty_days, "unplanned": unplanned}


def _day(day):
    return f"{WEEKDAYS[day.weekday()]} {day.day}/{day.month}"


def describe_review(review):
    """The review as short Italian lines (for the model and for her); [] when nothing changed."""
    lines = []
    if review["old"]:
        lines.append("Blocchi vecchi (il loro task non è più aperto): " + "; ".join(
            f"{block.title} ({_day(block.start.date())})" for block in review["old"]) + ".")
    if review["empty_days"]:
        lines.append("Giorni senza blocchi: " + ", ".join(_day(day) for day in review["empty_days"]) + ".")
    if review["unplanned"]:
        lines.append("Task con scadenza entro due settimane senza un blocco: " + "; ".join(
            f"{task.title} (scade {task.deadline.day}/{task.deadline.month})" for task in review["unplanned"]) + ".")
    return lines
