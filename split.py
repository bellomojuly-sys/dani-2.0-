"""D2-127: the week's split of hours, chosen by the model from her context.

Her words of 3 Dec: "se ho la review il 14, quella settimana si fanno 10 ore
di AMEXIO e 4 di Betsy; se AMEXIO l'ho chiuso, 8 di Betsy e 4 di AMEXIO — non
ho regole fisse, variano in base al contesto", and later "la deve fare in
automatico". So for every week of the planner's horizon the model chooses
the hours of Competenze, AMEXIO and Betsy, with a one-line reason, and code
checks them. A week whose answer is invalid keeps the D2-092 defaults: a
wrong answer never reaches the plan.

The model is asked only when what it looks at changes (her context, the key
events and the deadlines of the weeks), not on every refresh.
"""

import json
import re
from datetime import date, timedelta

from planner import DEFAULT_BUDGETS, MAX_MINUTES_PER_DAY, SATURDAY, free_slots, project_of

PROJECTS = [project for project, _ in DEFAULT_BUDGETS]
MIN_COMPETENZE = 7  # her 3 Dec: "competenze almeno 7"
MAX_PROJECT_HOURS = 30
KEY_WORDS = re.compile(r"review|presentazion|consegn|esame|deadline|portfolio|demo|cliente|gate|feedback", re.I)

SPLIT_SCHEMA = {
    "type": "function",
    "function": {
        "name": "set_week_hours",
        "description": (
            "Set, for every week listed, the hours of work on Competenze, AMEXIO and Betsy, with one short "
            "reason in Italian. Competenze gets at least 7 hours. Give more hours to the project with a review, "
            "a presentation or a deadline that week; fewer to a project that is closed or has nothing due."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "weeks": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "monday": {"type": "string", "description": "the week's Monday, YYYY-MM-DD"},
                            "Competenze": {"type": "number"},
                            "AMEXIO": {"type": "number"},
                            "Betsy": {"type": "number"},
                            "reason": {"type": "string"},
                        },
                        "required": ["monday", "Competenze", "AMEXIO", "Betsy", "reason"],
                    },
                },
            },
            "required": ["weeks"],
        },
    },
}


def free_hours(monday, events):
    """Hours she can work that week (Monday to Saturday, at most a full day each)."""
    minutes = 0
    for offset in range(SATURDAY + 1):
        day = monday + timedelta(days=offset)
        of_day = [event for event in events if event.start.date() == day]
        open_minutes = sum(int((end - start).total_seconds() // 60) for start, end in free_slots(day, of_day))
        minutes += min(MAX_MINUTES_PER_DAY, open_minutes)
    return minutes / 60


def week_facts(mondays, tasks, events):
    """What the model looks at, one line per week: the key events (reviews,
    presentations, deadlines…) and the project tasks due that week."""
    lines = []
    for monday in mondays:
        end = monday + timedelta(days=7)
        key = sorted({f"{event.start:%a %d/%m} {event.title}" for event in events
                      if monday <= event.start.date() < end and KEY_WORDS.search(event.title)})
        due = sorted(f"{task.deadline:%a %d/%m} {task.title}" for task in tasks
                     if task.deadline and monday <= task.deadline < end and project_of(task.title))
        lines.append(f"Week of {monday.isoformat()}: key events: {'; '.join(key) or 'none'}. "
                     f"Project tasks due: {'; '.join(due) or 'none'}.")
    return lines


def split_messages(context, facts):
    return [
        {"role": "system", "content": (
            "You plan Giulia's weeks. For each week choose the hours of work on her three projects "
            "(Competenze, AMEXIO, Betsy) and call set_week_hours once for all the weeks. Her defaults are "
            "Competenze 7, AMEXIO 6, Betsy 6; her rule: no fixed rules, the split follows the context "
            "(a review on the 14th: that week AMEXIO 10 and Betsy 4). Competenze is never under 7.\n\n"
            f"What she told you about herself and her rules:\n{context.strip() or '(nothing)'}")},
        {"role": "user", "content": "\n".join(facts)},
    ]


def ask_split(client, context, facts, model="deepseek-flash"):
    """One model call; returns the arguments of its set_week_hours call (unchecked)."""
    response = client.chat.completions.create(model=model, messages=split_messages(context, facts),
                                              tools=[SPLIT_SCHEMA])
    calls = response.choices[0].message.tool_calls or []
    call = next((call for call in calls if call.function.name == "set_week_hours"), None)
    if call is None:
        raise ValueError("the model did not call set_week_hours")
    try:
        return json.loads(call.function.arguments or "{}")
    except ValueError:
        raise ValueError("the model sent arguments that are not JSON") from None


def check_week(row, free):
    """(budgets, reason) of one week's answer, or ValueError."""
    hours = {}
    for project in PROJECTS:
        value = row.get(project)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{project}: hours are not a number")
        if not 0 <= value <= MAX_PROJECT_HOURS:
            raise ValueError(f"{project}: {value} hours is not possible")
        hours[project] = round(value * 2) / 2  # half hours
    if hours["Competenze"] < MIN_COMPETENZE:
        raise ValueError(f"Competenze under {MIN_COMPETENZE} hours")
    if sum(hours.values()) > free:
        raise ValueError(f"{sum(hours.values()):g} hours in a week with {free:g} free")
    reason = str(row.get("reason") or "").strip()
    if not reason:
        raise ValueError("no reason")
    return tuple((project, hours[project]) for project in PROJECTS), reason[:200]


def build_split(arguments, mondays, free):
    """{monday: {"budgets", "reason"}} for the weeks the answer gets right, and
    [problem, ...] for the others (they keep the defaults). ``free`` is
    {monday: free hours}."""
    rows = arguments.get("weeks") if isinstance(arguments, dict) else None
    if not isinstance(rows, list):
        return {}, ["no weeks in the answer"]
    chosen, problems = {}, []
    for row in rows:
        if not isinstance(row, dict):
            problems.append("a week that is not an object")
            continue
        try:
            monday = date.fromisoformat(str(row.get("monday", ""))[:10])
        except ValueError:
            problems.append(f"unknown week {row.get('monday')!r}")
            continue
        if monday not in mondays or monday in chosen:
            problems.append(f"unknown week {row.get('monday')!r}")
            continue
        try:
            budgets, reason = check_week(row, free[monday])
        except ValueError as problem:
            problems.append(f"{monday}: {problem}")
            continue
        chosen[monday] = {"budgets": budgets, "reason": reason}
    problems += [f"{monday}: missing" for monday in mondays if monday not in chosen
                 and not any(p.startswith(str(monday)) for p in problems)]
    return chosen, problems
