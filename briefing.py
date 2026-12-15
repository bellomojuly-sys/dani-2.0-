"""The morning message (D2-061, rewritten short in D2-078).

Giulia, 30 Nov: "io voglio un messaggio la mattina con i task della giornata,
breve". The first version stacked ten things in one message (events, the
planner's blocks, three priorities, cycle, focus, mood, sleep, mail, risks, a
quote, a question) and nobody could read it. Now it holds only:

  - the day, one line per event in time order (lessons, shifts, the blocks in
    her calendar), all-day events first;
  - "La cosa che conta oggi": the first open task of the dashboard's order
    that has a block in today's calendar (D2-100), with its deadline when it
    is past or within a week;
  - a warning for two events that overlap (a block "a lezione" is meant to sit
    inside a lesson, so that pair is not a conflict);
  - the cycle phase in one line, because she plans around it;
  - since D2-132, a short motivational sentence as the last line, every day
    (her 15 Dec: "una pillola motivazionale" with the morning plan).

Mail lives in the dashboard, not here. A pure function of the dashboard
state, without the model: no tokens, the same text for the same day, every
line checkable against the calendar.
"""

from datetime import date

from motivation import sentence_for

WEEKDAYS = ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica"]
MONTHS = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio",
          "agosto", "settembre", "ottobre", "novembre", "dicembre"]
TITLE_CHARS = 48
SOON_DAYS = 7  # a deadline within a week is named next to the task
INSIDE_A_LESSON = "a lezione"  # her own name for a block she does during a lesson


def _clock(iso):
    return iso[11:16]


def _short(title):
    title = " ".join(title.split())
    return title if len(title) <= TITLE_CHARS else title[: TITLE_CHARS - 1].rstrip() + "…"


def _conflicts(timed):
    """Pairs of today's timed events that overlap, except a block meant for a lesson."""
    found = []
    for index, first in enumerate(timed):
        for second in timed[index + 1:]:
            if second["start"] >= first["end"]:
                continue
            if INSIDE_A_LESSON in (first["title"] + " " + second["title"]).casefold():
                continue
            found.append(f"⚠ «{_short(second['title'])}» delle {_clock(second['start'])} "
                         f"è sopra «{_short(first['title'])}».")
    return found


def _in_today(task, events):
    """D2-100: the task has a block in today's calendar (same rule as the week review)."""
    from types import SimpleNamespace

    from week_review import covers

    return any(covers(SimpleNamespace(title=row["title"]), SimpleNamespace(title=task["title"])) for row in events)


def _what_matters(tasks, day, events=()):
    """D2-100: the first task of the dashboard's order that is in today's calendar.

    Before, it was simply the first open task: on 2 Dec it named Betsy, which had
    no block that day (her words: "Betsy non è neanche in programma"). A task
    with nothing in today's calendar is not "the thing that matters today"; with
    no such task the line is left out."""
    task = next((task for task in tasks if _in_today(task, events)), None)
    if task is None:
        return None
    line = f"La cosa che conta oggi: {_short(task['title'])}"
    if task.get("deadline"):
        deadline = date.fromisoformat(task["deadline"][:10])
        if deadline < day:
            line += f" (era per il {deadline.day}/{deadline.month})"
        elif (deadline - day).days <= SOON_DAYS:
            line += f" (scade il {deadline.day}/{deadline.month})"
    return line + "."


def build_briefing(state, focus=None, mood=None):
    """Return {"title", "text"} for the morning of ``state["today"]``.

    ``focus`` and ``mood`` are accepted for the callers of the first version and
    no longer shown: the message holds only the day (D2-078).
    """
    today = state["today"]
    day = date.fromisoformat(today)
    title = f"Buongiorno Giulia · {WEEKDAYS[day.weekday()]} {day.day} {MONTHS[day.month - 1]}"
    lines = []  # D2-100: the greeting is only in the title; Telegram and the app show title + text
    events = [row for row in state["events"] if row["start"][:10] == today]
    whole_day = [row for row in events if row["all_day"]]
    timed = sorted((row for row in events if not row["all_day"]), key=lambda row: row["start"])
    lines += [f"Tutto il giorno: {_short(row['title'])}" for row in whole_day]
    lines += [f"{_clock(row['start'])} {_short(row['title'])}" for row in timed]
    if not events:
        lines.append("Oggi il calendario è vuoto.")
    sunday = day.weekday() == 6
    extra = ["Oggi è domenica: riposo."] if sunday else []
    matters = None if sunday else _what_matters(state.get("tasks", []), day, events)
    if matters:
        extra.append(matters)
    extra += _conflicts(timed)
    cycle = state.get("cycle")
    if cycle:
        extra.append(f"Ciclo: fase {cycle['phase']} (stima). {cycle['hint']}".strip())
    if extra:
        lines += [""] + extra
    lines += ["", sentence_for(day)]  # D2-132: every day, Sunday and an empty day included
    return {"title": title, "text": "\n".join(lines)}
