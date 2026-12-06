"""D2-125: "oggi non chiudo Betsy, riprogrammala a domani"."""

import json
from datetime import date, datetime

import pytest

from models import AMSTERDAM, Event, Step, Task
from planner import plan_week
from postpone import build_postpone, describe_postpone, postponed_tasks

NOW = datetime(2026, 12, 7, 13, 0, tzinfo=AMSTERDAM)  # Monday
G02 = Task(id="g02", title="Betsy · G02 MCP + RAG", status="In Progress", duration_minutes=360,
           steps=[Step(text="Studio: MCP"), Step(text="Build: server MCP")])
G03 = Task(id="g03", title="Betsy · G03 agenti", status="Not Started", duration_minutes=240, order=3)


def block(title, day, hour, calendar="studio"):
    return Event(calendar=calendar, title=title, start=datetime(2026, 12, day, hour, tzinfo=AMSTERDAM),
                 end=datetime(2026, 12, day, hour + 2, tzinfo=AMSTERDAM))


def test_the_future_study_blocks_of_the_task_are_removed_and_nothing_else():
    events = [block("Betsy · G02 — Studio: MCP", 7, 10),   # this morning: done or not, it stays
              block("Betsy · G02 — Studio: MCP", 7, 14),   # later today: goes
              block("Betsy · G02 — Build: server MCP", 9, 10),  # Wednesday: goes
              block("AMEXIO · BE-17b", 7, 16),             # another task: stays
              block("Betsy · G02 review con Rud", 8, 13, calendar="Università")]  # not a study block: stays
    proposal = build_postpone({"tasks": ["t1"], "from_day": "2026-12-08"}, {"t1": G02}, events, NOW, "p1")
    assert proposal.from_day == date(2026, 12, 8) and [t.id for t in proposal.tasks] == ["g02"]
    assert [row.start[:13] for row in proposal.remove] == ["2026-12-07T14", "2026-12-09T10"]
    text = describe_postpone(proposal)
    assert "da mar 08/12" in text and "Tolgo questi 2 blocchi" in text and text.endswith("Confermi?")


@pytest.mark.parametrize("arguments, why", [
    ({"tasks": ["t9"], "from_day": "2026-12-08"}, "non trovo il task"),
    ({"tasks": [], "from_day": "2026-12-08"}, "quale task"),
    ({"tasks": ["t1"], "from_day": "domani"}, "non è una data valida"),
    ({"tasks": ["t1"], "from_day": "2026-12-07"}, "dopo oggi"),
    ({"tasks": ["t1"], "from_day": "2027-01-08"}, "quattro settimane"),
    ("t1", "richiesta non valida"),  # review 6 Dec: these two had no test
    ({"tasks": ["t1"] * 11, "from_day": "2026-12-08"}, "al massimo"),
])
def test_a_postpone_that_cannot_be_checked_is_refused(arguments, why):
    with pytest.raises(ValueError, match=why):
        build_postpone(arguments, {"t1": G02}, [], NOW, "p1")


def test_a_postponed_task_and_the_ones_after_it_wait_for_its_day():
    """Her 3 Dec: "se non ho chiuso il blocco 1 oggi non ha senso che domani inizi il blocco 2":
    the plan starts again from the first open step on the chosen day, and the next Betsy
    task does not jump ahead of it."""
    tasks = postponed_tasks([G02.model_copy(update={"order": 2}), G03], {"g02": date(2026, 12, 9)}, NOW.date())
    plan = plan_week(tasks, [], NOW.date(), budgets=(("Betsy", 6),), keep_working=False, anchors=(), weeks=1)
    assert plan["blocks"][0].start.date() == date(2026, 12, 9)
    assert plan["blocks"][0].step == "Studio: MCP"
    assert all(b.start.date() >= date(2026, 12, 9) for b in plan["blocks"])


def test_a_day_already_reached_changes_nothing():
    assert postponed_tasks([G02], {"g02": date(2026, 12, 7)}, NOW.date()) == [G02]
    assert postponed_tasks([G02], {}, NOW.date()) == [G02]
