"""D2-079: "ho finito X" — Dani marks those tasks Done in Notion by itself.

Giulia, 30 Nov: she sent a voice message saying she had closed the whole
G00 theory, and expected Dani to update Notion "anche senza che io glielo
dico". Her decision (b): Dani writes at once and tells her what it marked,
with an "Annulla" that puts every task back the way it was. This is the one
action that does not wait for a Conferma.

The model only names tasks by the references it was shown (t1, t2, ... in the
open-task list of chat.describe_state); code checks every reference, so the
model cannot mark a task that is not one of her open tasks, and keeps each
task's old status for the undo.
"""

from pydantic import BaseModel

MAX_DONE = 10

MARK_DONE_SCHEMA = {
    "type": "function",
    "function": {
        "name": "mark_done",
        "description": (
            "Mark open tasks as Done in her Notion when she says she finished or closed something "
            "(\"ho finito\", \"ho chiuso\", \"fatto\"), by text or by voice. Use the references of the open-task "
            "list (t1, t2, ...) of every task her words cover, and only those: if you are not sure a task is "
            "finished, ask her instead. It is written at once and she can undo it with one button."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "tasks": {"type": "array", "items": {"type": "string"}, "minItems": 1, "maxItems": MAX_DONE,
                          "description": "references from the open-task list, e.g. [\"t3\", \"t7\"]"},
            },
            "required": ["tasks"],
            "additionalProperties": False,
        },
    },
}


class DoneTask(BaseModel):
    id: str
    title: str
    status: str  # the status before Dani marked it Done: what "Annulla" puts back


class DoneRecord(BaseModel):
    """What Dani marked in one answer, kept so that "Annulla" can undo it."""

    kind: str = "done"
    id: str
    tasks: list[DoneTask]


def task_refs(tasks):
    """{"t1": task, ...}: the same numbering the model sees in the prompt."""
    return {f"t{number}": task for number, task in enumerate(tasks, 1)}


def build_done(arguments, refs):
    """The open tasks a mark_done call names, in order and once each; ValueError otherwise."""
    wanted = arguments.get("tasks") if isinstance(arguments, dict) else None
    if not isinstance(wanted, list) or not wanted:
        raise ValueError("non mi hai detto quali task segnare")
    if len(wanted) > MAX_DONE:
        raise ValueError(f"al massimo {MAX_DONE} task per volta")
    chosen = []
    for ref in wanted:
        task = refs.get(str(ref).strip())
        if task is None:
            raise ValueError(f"non trovo il task {ref!r} tra quelli aperti")
        if task not in chosen:
            chosen.append(task)
    return chosen


def describe_done(record, failed=()):
    """The answer: what is now Done, and what could not be written."""
    lines = ["Segnato come fatto in Notion:"] + [f"• {task.title}" for task in record.tasks]
    if failed:
        lines += ["", "Non sono riuscita a segnare:"] + [f"• {title}" for title in failed]
    return "\n".join(lines)
