"""D2-127: the week's split of hours, chosen by the model and checked by code."""

import json
from datetime import date, datetime
from types import SimpleNamespace

import pytest

from live import Live
from models import AMSTERDAM, Event, Task
from planner import plan_week
from split import ask_split, build_split, check_week, week_facts
from store import UserSettings

MON = date(2026, 12, 7)
NEXT = date(2026, 12, 14)
GOOD = {"monday": "2026-12-14", "Competenze": 7, "AMEXIO": 10, "Betsy": 4, "reason": "review AMEXIO il 14"}


def test_a_valid_week_becomes_its_budgets_and_reason():
    chosen, problems = build_split({"weeks": [GOOD]}, {MON, NEXT}, {MON: 35, NEXT: 35})
    assert chosen == {NEXT: {"budgets": (("Competenze", 7), ("AMEXIO", 10), ("Betsy", 4)),
                             "reason": "review AMEXIO il 14"}}
    assert problems == ["2026-12-07: missing"]  # that week keeps the defaults


@pytest.mark.parametrize("change, why", [
    ({"Competenze": 6}, "Competenze under 7"),
    ({"AMEXIO": "dieci"}, "not a number"),
    ({"Betsy": -1}, "not possible"),
    ({"Betsy": 40}, "not possible"),
    ({"AMEXIO": 20, "Betsy": 10}, "37 hours in a week with 35 free"),
    ({"reason": "  "}, "no reason"),
])
def test_each_wrong_week_is_refused(change, why):
    with pytest.raises(ValueError, match=why):
        check_week({**GOOD, **change}, 35)


def test_an_unknown_week_or_a_broken_answer_changes_nothing():
    assert build_split({"weeks": [{**GOOD, "monday": "2027-03-01"}]}, {NEXT}, {NEXT: 35})[0] == {}
    assert build_split({"weeks": "x"}, {NEXT}, {NEXT: 35}) == ({}, ["no weeks in the answer"])
    assert build_split(None, {NEXT}, {NEXT: 35})[0] == {}


def test_the_model_sees_the_key_events_and_the_project_deadlines_of_each_week():
    review = Event(calendar="Università", title="Review cliente AMEXIO", start=datetime(2026, 12, 14, 10, tzinfo=AMSTERDAM),
                   end=datetime(2026, 12, 14, 11, tzinfo=AMSTERDAM))
    gym = Event(calendar="personale", title="Palestra", start=datetime(2026, 12, 8, 8, tzinfo=AMSTERDAM),
                end=datetime(2026, 12, 8, 9, tzinfo=AMSTERDAM))
    g02 = Task(id="g", title="Betsy · G02", status="Not Started", deadline=date(2026, 12, 11))
    salute = Task(id="s", title="Salute · dentista", status="Not Started", deadline=date(2026, 12, 9))
    facts = week_facts([MON, NEXT], [g02, salute], [review, gym])
    assert facts == ["Week of 2026-12-07: key events: none. Project tasks due: Fri 11/12 Betsy · G02.",
                     "Week of 2026-12-14: key events: Mon 14/12 Review cliente AMEXIO. Project tasks due: none."]


def fake_client(calls):
    tool_calls = [SimpleNamespace(function=SimpleNamespace(name=name, arguments=arguments)) for name, arguments in calls]
    message = SimpleNamespace(content="", tool_calls=tool_calls or None)
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kwargs: SimpleNamespace(choices=[SimpleNamespace(message=message)]))))


def test_ask_split_returns_the_call_or_refuses_an_answer_without_it():
    assert ask_split(fake_client([("set_week_hours", json.dumps({"weeks": [GOOD]}))]), "", []) == {"weeks": [GOOD]}
    with pytest.raises(ValueError, match="did not call"):
        ask_split(fake_client([]), "", [])


def test_a_week_with_its_own_split_gets_those_hours():
    amexio = Task(id="a", title="AMEXIO · BE-18", status="Not Started")
    betsy = Task(id="b", title="Betsy · G02", status="Not Started")
    split = {NEXT: (("Competenze", 7), ("AMEXIO", 10), ("Betsy", 4))}
    plan = plan_week([amexio, betsy], [], MON, budgets=(("Competenze", 7), ("AMEXIO", 6), ("Betsy", 6)),
                     keep_working=False, anchors=(), weeks=2, week_budgets=split)

    def hours(task_id, monday):
        return sum((b.end - b.start).total_seconds() for b in plan["blocks"]
                   if b.task_id == task_id and monday <= b.start.date() < monday.replace(day=monday.day + 7)) / 3600
    assert (hours("a", MON), hours("b", MON)) == (6, 6)
    assert (hours("a", NEXT), hours("b", NEXT)) == (10, 4)


def test_live_asks_once_per_context_and_a_failure_keeps_the_defaults():
    asked = []

    def choose(context, facts):
        asked.append(context)
        if context == "rotto":
            raise RuntimeError("model down")
        return {"weeks": [GOOD]}

    now = datetime(2026, 12, 7, 9, tzinfo=AMSTERDAM)
    live = Live(lambda: [], lambda start, end: [], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: now, choose_split=choose)
    live.refresh("all")
    assert live.update_split("ctx") is True and live.update_split("ctx") is False
    assert asked == ["ctx"]
    rows = live.state(UserSettings())["week_hours"]
    assert rows == [{"week": "2026-12-14", "hours": {"Competenze": 7, "AMEXIO": 10, "Betsy": 4},
                     "reason": "review AMEXIO il 14"}]
    assert live.update_split("rotto") is True
    assert live.state(UserSettings())["week_hours"] == [] and "model down" in live.split_problems[0]
