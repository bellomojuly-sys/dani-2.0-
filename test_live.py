"""The cache with fake sources and a fixed clock: no Notion, no download, no LLM."""

import json
from datetime import date, datetime, timedelta

import pytest

from cycle import CycleSettings
from ical_client import read_calendars
from live import Live
from models import AMSTERDAM
from notion_client import task_from_page
from store import UserSettings, hide_event

with open("fixtures/notion_query.json") as handle:
    TASKS = [task_from_page(page) for page in json.load(handle)["results"]]
with open("fixtures/calendar.ics", "rb") as handle:
    ICS = handle.read()

NOW = datetime(2026, 11, 10, 13, 21, 5, tzinfo=AMSTERDAM)  # a Tuesday



@pytest.fixture(autouse=True)
def _no_weekly_anchors(monkeypatch):
    """Rud's Tuesday (D2-116) is off here; its own tests pass the anchors."""
    import planner
    monkeypatch.setattr(planner, "WEEKLY_ANCHORS", ())


def _events(start, end):
    return read_calendars(["fixture"], start, end, fetch=lambda url: ICS)


def _reverse_priority(tasks, today, context):
    rows = [{"rank": n, "id": t.id, "title": t.title, "reason": f"perché {n}"} for n, t in enumerate(reversed(tasks), 1)]
    return {"ok": True, "reason": "validated", "priority": rows}


def _live(fetch_tasks=lambda: list(TASKS), fetch_events=_events, prioritize=_reverse_priority, now=NOW):
    return Live(fetch_tasks, fetch_events, prioritize, clock=lambda: now)


def test_before_any_refresh_the_state_is_empty_and_says_never_updated():
    state = _live().state(UserSettings())
    assert state["tasks"] == [] and state["events"] == []
    assert state["sources"]["notion"] == {"ok": None, "at": None, "error": None}
    assert state["sources"]["gmail"]["error"] == "non collegato"


def test_refresh_records_time_and_ok_for_each_source():
    live = _live()
    live.refresh("all")
    state = live.state(UserSettings())
    assert state["sources"]["notion"] == {"ok": True, "at": "2026-11-10T13:21:05+01:00", "error": None}
    assert state["sources"]["calendar"]["ok"] is True
    assert len(state["tasks"]) == 3
    assert state["now"] == "2026-11-10T13:21:05+01:00" and state["days"][0] == "2026-11-10" and len(state["days"]) == 7
    assert state["calendars"] == ["studio"]


def test_a_failing_source_keeps_the_last_good_data_and_shows_the_error():
    answers = iter([list(TASKS), RuntimeError("Notion answered HTTP 502: bad gateway")])

    def fetch_tasks():
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    live = _live(fetch_tasks=fetch_tasks)
    live.refresh("notion")
    live.refresh("notion")
    state = live.state(UserSettings())
    assert len(state["tasks"]) == 3  # still the first answer
    assert state["sources"]["notion"]["ok"] is False
    assert state["sources"]["notion"]["error"] == "Notion answered HTTP 502: bad gateway"


def test_an_unexpected_error_shows_only_its_type():
    def broken(start, end):
        raise KeyError("https://secret-address")

    live = _live(fetch_events=broken)
    live.refresh("calendar")
    assert live.state(UserSettings())["sources"]["calendar"]["error"] == "KeyError"


def test_unknown_source_is_refused():
    with pytest.raises(ValueError, match="unknown source 'gmail'"):
        _live().refresh("gmail")


def test_priority_is_asked_once_until_tasks_or_context_change():
    calls = []

    def prioritize(tasks, today, context):
        calls.append(context)
        return _reverse_priority(tasks, today, context)

    live = _live(prioritize=prioritize)
    live.refresh("all")
    assert live.update_priority("rules A") is True
    assert live.update_priority("rules A") is False  # nothing changed: no LLM call
    assert live.update_priority("rules B") is True  # the context changed
    live.tasks = live.tasks[:2]
    assert live.update_priority("rules B") is True  # the tasks changed
    assert calls == ["rules A", "rules B", "rules B"]


def test_verified_priority_orders_the_tasks_and_carries_the_reasons():
    live = _live()
    live.refresh("all")
    live.update_priority("")
    state = live.state(UserSettings())
    assert [task["title"] for task in state["tasks"]] == [task.title for task in reversed(TASKS)]
    assert state["tasks"][0]["reason"] == "perché 1"
    assert state["priority"] == {"ok": True, "reason": "validated"}


def test_a_priority_made_for_another_context_is_not_shown_as_verified():
    live = _live()
    live.refresh("all")
    live.update_priority("old context")
    state = live.state(UserSettings(context="new context"))
    assert state["priority"]["ok"] is False
    assert state["tasks"][0]["reason"] is None


def test_dropping_a_ticked_task_keeps_the_verified_order_without_a_new_call():
    calls = []

    def prioritize(tasks, today, context):
        calls.append(1)
        return _reverse_priority(tasks, today, context)

    live = _live(prioritize=prioritize)
    live.refresh("all")
    live.update_priority("")
    live.drop_task(TASKS[2].id)
    state = live.state(UserSettings())
    assert [task["title"] for task in state["tasks"]] == [TASKS[1].title, TASKS[0].title]
    assert state["priority"]["ok"] is True
    assert live.update_priority("") is False and calls == [1]
    assert live.find_task(TASKS[2].id) is None and live.find_task(TASKS[0].id) is TASKS[0]


def test_events_are_tickable_only_in_the_chosen_calendars():
    live = _live()
    live.refresh("all")
    assert all(event["tickable"] for event in live.state(UserSettings(tickable_calendars=["Studio"]))["events"])
    assert not any(event["tickable"] for event in live.state(UserSettings(tickable_calendars=["personale"]))["events"])


def test_no_study_block_is_proposed_in_the_past():
    live = _live()  # it is 13:21
    live.refresh("all")
    first = live.state(UserSettings())["blocks"][0]
    assert first["start"] == "2026-11-10T13:30:00+01:00"  # the next quarter of an hour
    midnight = _live(now=datetime(2026, 11, 10, 0, 0, tzinfo=AMSTERDAM))
    midnight.refresh("all")
    assert midnight.state(UserSettings())["blocks"]  # 00:00 exactly: nothing is "past", no error


def test_a_hidden_event_disappears_and_frees_its_time_for_study():
    live = _live(now=datetime(2026, 11, 10, 8, 0, tzinfo=AMSTERDAM))
    live.refresh("all")
    before = live.state(UserSettings())
    lesson = next(event for event in before["events"] if event["title"] == "Lezione MA-AAI")
    hidden = hide_event(UserSettings(), live.find_event(lesson["key"]), NOW)
    after = live.state(hidden)
    assert lesson["key"] not in [event["key"] for event in after["events"]]
    assert len(after["events"]) == len(before["events"]) - 1
    assert after["blocks"][0]["start"] == "2026-11-10T10:00:00+01:00"  # the lesson's slot is free now
    assert before["blocks"][0]["start"] != "2026-11-10T10:00:00+01:00"


def test_cycle_is_in_the_state_only_when_set():
    live = _live()
    assert live.state(UserSettings())["cycle"] is None
    cycle = live.state(UserSettings(cycle=CycleSettings(start=date(2026, 11, 8))))["cycle"]
    assert cycle["phase"] == "in arrivo" and cycle["late_days"] == 2 and cycle["next_start"] == "2026-11-08"


def test_a_rejected_block_is_not_planned_but_the_task_stays_listed():
    live = _live()
    live.refresh("all")
    with_blocks = live.state(UserSettings())
    planned = {block["task_id"] for block in with_blocks["blocks"]}
    rejected_id = sorted(planned)[0]
    state = live.state(UserSettings(rejected_blocks=[rejected_id]))
    assert rejected_id not in {block["task_id"] for block in state["blocks"]}
    assert rejected_id in [task["id"] for task in state["tasks"]]  # still a task to do
    assert state["rejected_blocks"] == [rejected_id]


def test_force_asks_again_with_the_same_tasks_and_context():
    from live import Live

    asked = []
    live = Live(lambda: [], lambda s, e: [], lambda t, d, c: asked.append(1) or {"ok": False, "reason": "x", "priority": None},
                clock=lambda: __import__("datetime").datetime(2026, 11, 24, tzinfo=__import__("models").AMSTERDAM))
    assert live.update_priority("c") is True and live.update_priority("c") is False
    assert live.update_priority("c", force=True) is True and len(asked) == 2


# --- D2-076: the week after, for the chat only --------------------------------------


def test_one_calendar_read_covers_the_horizon_and_only_the_shown_week_is_events():
    from models import Event

    asked = []

    def fetch(start, end):
        asked.append((start, end))
        def at(day):
            return datetime(2026, 11, day, 10, tzinfo=AMSTERDAM)
        return [Event(calendar="studio", title=f"giorno {day}", start=at(day), end=at(day).replace(hour=11))
                for day in (9, 10, 16, 17, 23)]

    live = _live(fetch_events=fetch)
    live.refresh("calendar")
    # One call, from this Monday (D2-092: the past days count toward the budgets) to the end of
    # the planner's four weeks (D2-124); the shown week and the 7 days after stay as they were.
    assert asked == [(date(2026, 11, 9), date(2026, 12, 7))]
    assert [e.title for e in live.earlier_events] == ["giorno 9"]  # counted, never shown
    state = live.state(hide_event(UserSettings(), live.later_events[1], NOW))
    assert [e["title"] for e in state["events"]] == ["giorno 10", "giorno 16"]
    assert [e["title"] for e in state["later_events"]] == ["giorno 17"]  # a hidden event stays hidden
    assert [e.title for e in live.events] == ["giorno 10", "giorno 16"]  # every other check keeps the shown week


# --- D2-084: the tasks she closed this week ---------------------------------------------


def test_recent_done_is_read_with_the_tasks_and_a_failure_keeps_the_last_list():
    asked, answers = [], iter([[{"title": "G00", "area": "University", "done": "2026-11-09"}], RuntimeError("502")])

    def recent(since):
        asked.append(since)
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    live = Live(lambda: list(TASKS), _events, _reverse_priority, clock=lambda: NOW, fetch_recent_done=recent)
    live.refresh("notion")
    assert asked == [date(2026, 11, 3)]  # seven days back
    live.refresh("notion")
    state = live.state(UserSettings())
    assert state["recent_done"] == [{"title": "G00", "area": "University", "done": "2026-11-09"}]
    assert state["sources"]["notion"]["ok"] is True  # the open tasks still came


# --- D2-092: the week by project budgets in the dashboard -----------------------------


def test_the_state_plans_by_budget_and_this_mondays_hours_count():
    from models import Event, Task

    def fetch(start, end):
        # Monday 9 Nov (before "today", Tuesday 10): 2 h of G01 already done.
        monday = datetime(2026, 11, 9, 10, tzinfo=AMSTERDAM)
        return [Event(calendar="studio", title="Betsy · G01", start=monday, end=monday.replace(hour=12))]

    tasks = [Task(id="g01", title="Betsy · G01", status="Not Started", duration_minutes=180)]
    live = _live(fetch_tasks=lambda: tasks, fetch_events=fetch)
    live.refresh()
    state = live.state(UserSettings())
    this_week = [b for b in state["blocks"] if b["start"] < "2026-11-16"]
    hours = lambda blocks: sum(
        (datetime.fromisoformat(b["end"]) - datetime.fromisoformat(b["start"])).total_seconds() / 3600 for b in blocks)
    assert hours(this_week) == 1  # 3 h estimated, 2 done on Monday: 1 h left this week
    assert state["budget_short"] == []  # Betsy's 6 h are not short: there is no more Betsy work
    assert all(e["title"] != "Betsy · G01" for e in state["events"])  # Monday is counted, not shown


def test_the_real_times_of_done_tasks_reach_the_planner_and_a_failure_keeps_them():
    from models import Task

    answers = iter([[{"title": "AMEXIO · x", "estimated": 60, "actual": 120},
                     {"title": "AMEXIO · y", "estimated": 60, "actual": 120}], RuntimeError("502")])

    def times():
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer

    tasks = [Task(id="a", title="AMEXIO · a", status="Not Started", duration_minutes=60)]
    live = Live(lambda: tasks, lambda start, end: [], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: NOW, fetch_done_times=times)
    live.refresh()
    assert live.state(UserSettings())["estimate_ratios"] == {"AMEXIO": 2.0}
    live.refresh()  # the second read fails: the ratios stay
    state = live.state(UserSettings())
    assert state["estimate_ratios"] == {"AMEXIO": 2.0}
    first_week = [b for b in state["blocks"] if b["start"] < "2026-11-16"]
    assert sum((datetime.fromisoformat(b["end"]) - datetime.fromisoformat(b["start"])).seconds for b in first_week) == 2 * 3600



def test_the_sub_phases_of_project_tasks_are_read_at_most_every_five_minutes():
    from models import Task

    clock = {"now": NOW}
    asked = []

    def steps(task_id):
        asked.append(task_id)
        if len(asked) > 1:
            raise RuntimeError("Notion 502")
        return {"steps": [{"text": "Build: server MCP", "done": False}], "goal": "MCP"}

    tasks = [Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=60),
             Task(id="d", title="D2-103 — Calendario", status="Not Started")]
    live = Live(lambda: tasks, lambda start, end: [], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: clock["now"], fetch_steps=steps)
    live.refresh("notion")
    live.refresh("notion")  # within 5 minutes: not read again
    assert asked == ["g02"]  # only the project task
    clock["now"] = NOW + timedelta(minutes=6)
    live.refresh("notion")  # read again, fails: the last good steps stay
    assert asked == ["g02", "g02"]
    g02 = live.find_task("g02")
    assert [s.text for s in g02.steps] == ["Build: server MCP"] and g02.goal == "MCP"



def test_the_plan_reaches_three_weeks_ahead_and_the_steps_go_on_across_weeks():
    """D2-124, her 3 Dec: "se guardo da qui a 3 settimane devo avere già l'idea dei blocchi"."""
    from models import Event, Step, Task

    far = Event(calendar="studio", title="Betsy · G02 — Studio", start=datetime(2026, 11, 30, 10, tzinfo=AMSTERDAM),
                end=datetime(2026, 11, 30, 12, tzinfo=AMSTERDAM))
    g02 = Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=60 * 200,
               steps=[Step(text=f"Fase {n}") for n in range(1, 21)])
    live = Live(lambda: [g02], lambda start, end: [far], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: NOW)
    live.refresh("all")
    blocks = live.state(UserSettings())["blocks"]
    assert max(block["start"][:10] for block in blocks) >= "2026-11-30"  # the fourth week has blocks
    steps = [block["step"] for block in blocks]
    assert steps == sorted(steps, key=lambda text: int(text.split()[1]))  # never a step before the one it follows
    assert not any(block["start"].startswith("2026-11-30T10") for block in blocks)  # the far event is busy


def test_a_first_failed_read_of_the_steps_leaves_the_task_as_it_is_and_no_split_without_a_model():
    # Review 6 Dec: these two branches had no test.
    from models import Task

    def steps(task_id):
        raise RuntimeError("Notion 502")

    task = Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=60)
    live = Live(lambda: [task], lambda start, end: [], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: NOW, fetch_steps=steps)
    live.refresh("notion")
    assert live.find_task("g02") == task  # no steps, nothing invented
    assert live.update_split("ctx") is False  # no model for the split: nothing is asked


# --- D2-130: edges mutation testing showed were never checked ------------------------------

from dashboard import DAYS_AHEAD  # noqa: E402
from live import LATER_DAYS, STEPS_SECONDS  # noqa: E402
from models import Event, Task  # noqa: E402


def test_a_new_live_is_not_tired_and_each_refresh_says_if_it_worked():
    live = _live()
    assert live.tired(NOW.date()) is False
    assert live.refresh_tasks() is True and live.refresh_events() is True

    def broken(*args):
        raise RuntimeError("down")

    assert Live(broken, broken, _reverse_priority, clock=lambda: NOW).refresh_tasks() is False
    assert Live(broken, broken, _reverse_priority, clock=lambda: NOW).refresh_events() is False


def test_the_events_are_split_into_shown_week_next_week_and_horizon_at_their_exact_edges():
    import planner
    today = NOW.date()
    week_end = today + timedelta(days=DAYS_AHEAD)
    later_end = week_end + timedelta(days=LATER_DAYS)
    asked = []

    def on(day, title):
        start = datetime.combine(day, datetime.min.time(), AMSTERDAM).replace(hour=10)
        return Event(calendar="c", title=title, start=start, end=start + timedelta(hours=1))

    def fetch(start, end):
        asked.append((start, end))
        return [on(week_end - timedelta(days=1), "shown"), on(week_end, "later"),
                on(later_end - timedelta(days=1), "later end"), on(later_end, "horizon")]

    live = Live(lambda: [], fetch, _reverse_priority, clock=lambda: NOW)
    live.refresh_events()
    monday = today - timedelta(days=today.weekday())
    assert asked == [(monday, monday + timedelta(weeks=planner.HORIZON_WEEKS))] and later_end < asked[0][1]
    assert [e.title for e in live.events] == ["shown"]
    assert [e.title for e in live.later_events] == ["later", "later end"]
    assert [e.title for e in live.horizon_events] == ["horizon"]


def test_the_steps_are_read_again_once_five_minutes_have_passed():
    clock = [NOW]
    reads = []
    live = Live(lambda: [Task(id="b", title="Betsy G02", status="Not Started")], lambda s, e: [], _reverse_priority,
                clock=lambda: clock[0], fetch_steps=lambda task_id: reads.append(task_id) or {"steps": [], "goal": None})
    live.refresh_tasks()
    clock[0] = NOW + timedelta(seconds=STEPS_SECONDS)
    live.refresh_tasks()
    assert reads == ["b", "b"]


def test_a_new_deadline_asks_the_priority_again():
    tasks = [Task(id="a", title="A", status="Not Started", deadline=date(2026, 11, 20))]
    live = Live(lambda: list(tasks), lambda s, e: [], _reverse_priority, clock=lambda: NOW)
    live.refresh_tasks()
    assert live.update_priority("ctx") is True
    tasks[0] = tasks[0].model_copy(update={"deadline": date(2026, 11, 21)})
    live.refresh_tasks()
    assert live.update_priority("ctx") is True


def test_the_plan_gets_the_split_of_each_week(monkeypatch):
    import live as live_module
    seen = {}

    def plan_week(*args, **kwargs):
        seen.update(kwargs)
        return {"blocks": [], "unplaced": [], "short": []}

    monkeypatch.setattr(live_module, "plan_week", plan_week)
    live = _live()
    monday = date(2026, 11, 9)
    live.week_split = {monday: {"budgets": (("Competenze", 7), ("AMEXIO", 8), ("Betsy", 5)), "reason": "r"}}
    live.state(UserSettings())
    assert seen["week_budgets"] == {monday: (("Competenze", 7), ("AMEXIO", 8), ("Betsy", 5))}
