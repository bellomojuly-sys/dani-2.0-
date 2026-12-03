"""D2-125: "oggi non chiudo Betsy, riprogrammala a domani".

Her words of 3 Dec: she wants to say that she will not do a task today and
have Dani move it to another day (tomorrow, next week). The task gets a
"not before" date (UserSettings.postponed); its blocks already in the study
calendar from now on are removed with the same yes, and the planner places
the work again from that day. Because the planner starts from the first
sub-phase not ticked, block 2 never comes before block 1 is finished.

The model only names tasks by their references (t1, t2, ... of the open-task
list) and the day; code checks both, finds the blocks to remove and builds
the preview. Nothing is written before her Conferma.
"""

from datetime import date, timedelta

from pydantic import BaseModel

from week_review import WEEKDAYS, covers

MAX_POSTPONE = 5
MAX_DAYS_AHEAD = 27  # inside the planner's four weeks (D2-124)
STUDY_CALENDAR = "studio"  # only the blocks Dani writes are removed, never a lesson or a shift

POSTPONE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "postpone_task",
        "description": (
            "When she says she will not do or finish an open task today and wants it later "
            "(\"oggi non chiudo Betsy, riprogrammala a domani\", \"spostalo alla settimana prossima\"), "
            "propose to move it: give the references of the open-task list (t1, t2, ...) and the first day it "
            "may be planned again (YYYY-MM-DD; \"settimana prossima\" is next Monday). This only creates a "
            "proposal: she confirms it, then its future study blocks are removed and the work is planned again "
            "from that day."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tasks": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": MAX_POSTPONE,
                          "description": "references from the open-task list, e.g. [\"t2\"]"},
                "from_day": {"type": "string", "description": "first day it may be planned again, YYYY-MM-DD"},
            },
            "required": ["tasks", "from_day"],
            "additionalProperties": False,
        },
    },
}

POSTPONE_RULE = (
    "When she says she will not do a task today and wants it moved to another day, call postpone_task "
    "with its references and the day: she confirms it with a button."
)


class PostponedTask(BaseModel):
    id: str
    title: str


class RemovedBlock(BaseModel):
    key: str
    title: str
    start: str


class PostponeProposal(BaseModel):
    """Tasks to plan again from ``from_day``, waiting for her Confirm."""

    kind: str = "postpone"
    id: str
    title: str
    tasks: list[PostponedTask]
    from_day: date
    remove: list[RemovedBlock] = []
    warnings: list[str] = []


def build_postpone(arguments, refs, events, now, proposal_id):
    """Check a postpone_task call and return a PostponeProposal, or raise ValueError.

    ``refs`` is {"t1": task, ...}; ``events`` are the calendar events of the
    horizon. The blocks removed are the study-calendar events of those tasks
    that have not ended yet."""
    if not isinstance(arguments, dict):
        raise ValueError("richiesta non valida")
    wanted = arguments.get("tasks")
    if not isinstance(wanted, list) or not wanted:
        raise ValueError("non mi hai detto quale task spostare")
    if len(wanted) > MAX_POSTPONE:
        raise ValueError(f"al massimo {MAX_POSTPONE} task per volta")
    chosen = []
    for ref in wanted:
        task = refs.get(str(ref).strip())
        if task is None:
            raise ValueError(f"non trovo il task {ref!r} tra quelli aperti")
        if task not in chosen:
            chosen.append(task)
    try:
        from_day = date.fromisoformat(str(arguments.get("from_day", ""))[:10])
    except ValueError:
        raise ValueError("il giorno non è una data valida") from None
    today = now.date()
    if from_day <= today:
        raise ValueError("il giorno deve essere dopo oggi")
    if from_day > today + timedelta(days=MAX_DAYS_AHEAD):
        raise ValueError("al massimo quattro settimane avanti")
    remove = [RemovedBlock(key=event.key, title=event.title, start=event.start.isoformat())
              for event in sorted(events, key=lambda event: event.start)
              if event.calendar.casefold() == STUDY_CALENDAR and not event.all_day and event.end > now
              and any(covers(event, task) for task in chosen)]
    return PostponeProposal(id=proposal_id, title=" + ".join(task.title for task in chosen),
                            tasks=[PostponedTask(id=task.id, title=task.title) for task in chosen],
                            from_day=from_day, remove=remove)


def say_day(day):
    return f"{WEEKDAYS[day.weekday()]} {day:%d/%m}"


def describe_postpone(proposal):
    """The preview, in her words."""
    lines = [f"Sposto «{proposal.title}»: lo ripianifico da {say_day(proposal.from_day)}, "
             "ripartendo dalla prima fase non spuntata."]
    if proposal.remove:
        lines.append(f"Tolgo {'questo blocco' if len(proposal.remove) == 1 else f'questi {len(proposal.remove)} blocchi'}"
                     " già in calendario:")
        lines += [f"• {row.start[8:10]}/{row.start[5:7]} {row.start[11:16]} {row.title}" for row in proposal.remove]
    lines.append("Confermi?")
    return "\n".join(lines)


def postponed_tasks(tasks, postponed, today):
    """The tasks with her "not before" dates applied as their earliest start;
    a date already reached no longer changes anything."""
    moved = []
    for task in tasks:
        day = postponed.get(task.id)
        if day is not None and day > today and (task.earliest_start is None or task.earliest_start < day):
            task = task.model_copy(update={"earliest_start": day})
        moved.append(task)
    return moved
