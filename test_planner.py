"""The planner is deterministic: same tasks + same events = same blocks.
Every rule (Sunday, window, daily cap, minimum block, all-day events) has a
test that fails when the rule is removed."""

import pytest
from datetime import date, datetime

from datetime import time

from models import AMSTERDAM, Event, Task
from planner import (
    DAY_START,
    DEFAULT_TASK_MINUTES,
    END_HOUR,
    MAX_MINUTES_PER_DAY,
    SHIFT_END_HOUR,
    free_slots,
    is_work_event,
    plan_study_blocks,
)

MONDAY = date(2026, 11, 9)
SUNDAY = date(2026, 11, 15)



@pytest.fixture(autouse=True)
def _no_weekly_anchors(monkeypatch):
    """Rud's Tuesday (D2-116) is off here; its own tests pass the anchors.
    The tests written for two weeks keep two weeks; the D2-124 tests pass ``weeks``."""
    import planner
    monkeypatch.setattr(planner, "WEEKLY_ANCHORS", ())
    monkeypatch.setattr(planner, "HORIZON_WEEKS", 2)


def _at(day, hour, minute=0):
    return datetime.combine(day, datetime.min.time(), tzinfo=AMSTERDAM).replace(hour=hour, minute=minute)


def _event(day, start_hour, end_hour, title="busy", all_day=False, calendar="c"):
    return Event(calendar=calendar, title=title, start=_at(day, start_hour), end=_at(day, end_hour), all_day=all_day)


def _task(task_id, minutes=None, title=None):
    return Task(id=task_id, title=title or task_id, status="Not Started", duration_minutes=minutes)


def test_empty_day_is_one_slot_from_day_start_to_the_evening():
    start = _at(MONDAY, DAY_START.hour, DAY_START.minute)
    assert free_slots(MONDAY, []) == [(start, _at(MONDAY, END_HOUR))]


def test_no_slot_begins_before_ten():
    # Even with an empty calendar (no routine or gym events), the morning is
    # taken by the routine: the first possible block starts at 10:00 (her 3 Dec).
    plan = plan_study_blocks([_task("a", 60)], [], [MONDAY])
    assert plan["blocks"][0].start == _at(MONDAY, 10)


def test_a_shift_day_has_no_slot_after_sixteen():
    shift = _event(MONDAY, 17, 23, title="turno", calendar="lavoro")
    slots = free_slots(MONDAY, [shift])
    assert slots == [(_at(MONDAY, 10), _at(MONDAY, SHIFT_END_HOUR))]


def test_the_shift_cuts_the_day_even_when_it_starts_after_the_window():
    # 6 hours fit between 10:00 and 16:00; 7 would spill past 16:00 and must not.
    shift = _event(MONDAY, 17, 23, title="turno", calendar="Lavoro")  # case-insensitive
    plan = plan_study_blocks([_task("a", 6 * 60), _task("b", 7 * 60)], [shift], [MONDAY])
    assert [block.task_id for block in plan["blocks"]] == ["a"]
    assert plan["blocks"][0].end == _at(MONDAY, 16)
    assert [task.id for task in plan["unplaced"]] == ["b"]


def test_a_day_without_a_shift_keeps_the_evening_until_twenty():
    lesson = _event(MONDAY, 10, 12, title="Lezione", calendar="Università")
    slots = free_slots(MONDAY, [lesson])
    assert slots[-1][1] == _at(MONDAY, END_HOUR)


def test_is_work_event_knows_the_work_calendars():
    assert is_work_event(_event(MONDAY, 17, 23, calendar="lavoro"))
    assert is_work_event(_event(MONDAY, 17, 23, calendar="Eitje turni"))
    assert not is_work_event(_event(MONDAY, 10, 12, calendar="studio"))
    assert not is_work_event(_event(MONDAY, 10, 12, calendar="Università"))


def test_sunday_has_no_free_slots():
    assert free_slots(SUNDAY, []) == []


def test_a_timed_event_splits_the_day_in_two_slots():
    slots = free_slots(MONDAY, [_event(MONDAY, 12, 13)])
    assert slots == [(_at(MONDAY, 10), _at(MONDAY, 12)), (_at(MONDAY, 13), _at(MONDAY, 20))]


def test_an_all_day_event_does_not_block_time():
    assert free_slots(MONDAY, [_event(MONDAY, 0, 23, all_day=True)]) == free_slots(MONDAY, [])


def test_events_outside_the_window_are_ignored_and_edges_are_clipped():
    slots = free_slots(MONDAY, [_event(MONDAY, 6, 8), _event(MONDAY, 19, 23)])
    assert slots == [(_at(MONDAY, 10), _at(MONDAY, 19))]


def test_a_gap_shorter_than_the_minimum_block_is_not_offered():
    slots = free_slots(MONDAY, [_event(MONDAY, 9, 10), _event(MONDAY, 10, 20)])
    # 09:00-10:00 and 10:00-20:00 touch each other and leave no gap at all.
    assert slots == []
    slots = free_slots(MONDAY, [_event(MONDAY, 9, 12), _event(MONDAY, 12, 13), _event(MONDAY, 13, 20)])
    assert slots == []


def test_tasks_are_placed_in_the_given_order_in_the_first_slot_that_fits():
    plan = plan_study_blocks([_task("a", 60), _task("b", 90)], [_event(MONDAY, 9, 10)], [MONDAY])
    assert [(block.task_id, block.start, block.end) for block in plan["blocks"]] == [
        ("a", _at(MONDAY, 10), _at(MONDAY, 11)),
        ("b", _at(MONDAY, 11), _at(MONDAY, 12, 30)),
    ]
    assert plan["unplaced"] == []


def test_a_task_without_estimate_takes_the_default_length():
    plan = plan_study_blocks([_task("a")], [], [MONDAY])
    block = plan["blocks"][0]
    assert (block.end - block.start).total_seconds() == DEFAULT_TASK_MINUTES * 60


def test_daily_cap_pushes_work_to_the_next_day():
    tasks = [_task("a", MAX_MINUTES_PER_DAY), _task("b", 60)]
    plan = plan_study_blocks(tasks, [], [MONDAY, date(2026, 11, 10)])
    assert plan["blocks"][0].start.date() == MONDAY
    assert plan["blocks"][1].start.date() == date(2026, 11, 10)


def test_a_task_that_fits_nowhere_is_reported_not_squeezed():
    plan = plan_study_blocks([_task("huge", 10 * 60)], [], [MONDAY])
    assert plan["blocks"] == []
    assert [task.id for task in plan["unplaced"]] == ["huge"]


def test_nothing_is_planned_on_sunday():
    plan = plan_study_blocks([_task("a", 60)], [], [SUNDAY])
    assert plan["blocks"] == [] and [t.id for t in plan["unplaced"]] == ["a"]


def test_same_input_gives_the_same_plan():
    tasks = [_task("a", 45), _task("b", 120), _task("c")]
    events = [_event(MONDAY, 11, 14), _event(MONDAY, 16, 17)]
    first = plan_study_blocks(tasks, events, [MONDAY])
    second = plan_study_blocks(tasks, events, [MONDAY])
    assert first == second


# --- D2-092: the week by project budgets ----------------------------------------------

from datetime import timedelta

from planner import (
    DEFAULT_BUDGETS,
    PROJECT_BLOCK_MINUTES,
    minutes_in_calendar,
    plan_week,
    planning_days,
    project_of,
)

THURSDAY = date(2026, 12, 3)
NEXT_MONDAY = date(2026, 12, 7)


def _minutes(blocks, word, monday=None):
    return sum(
        int((b.end - b.start).total_seconds() // 60)
        for b in blocks
        if word in b.title.casefold() and (monday is None or monday <= b.start.date() < monday + timedelta(days=7))
    )


def _her_tasks():
    """Her dashboard order of 3 Dec: the Dani and Salute tasks come in between."""
    return [
        _task("dani", title="D2-103 — Calendario: tasks"),
        _task("g01", title="Betsy · G01 One agent"),
        _task("comp", minutes=6 * 60, title="Misurazione competenze AI Engineer"),
        _task("g02", title="Betsy · G02 MCP + RAG"),
        _task("be17", title="BE-17b · AMEXIO · Integrare con la piattaforma di Robin"),
        _task("salute", title="D2-109 — Salute: Fitbit"),
    ]


def test_project_of_reads_the_title_and_ignores_case():
    assert project_of("Betsy · G01 One agent") == "Betsy"
    assert project_of("DB-05 · amexio · dashboard") == "AMEXIO"
    assert project_of("Python · Essentials 1") == "Competenze"
    assert project_of("D2-109 — Salute") is None


def test_planning_days_are_monday_to_saturday_of_this_week_from_today_and_of_next_week():
    assert planning_days(THURSDAY) == [date(2026, 12, d) for d in (3, 4, 5, 7, 8, 9, 10, 11, 12)]
    assert planning_days(date(2026, 12, 6)) == [date(2026, 12, d) for d in (7, 8, 9, 10, 11, 12)]  # Sunday


def test_calendar_hours_of_a_project_count_and_other_weeks_do_not():
    lesson = _event(NEXT_MONDAY, 10, 12, title="Python · Essentials 1")
    week_after = _event(NEXT_MONDAY + timedelta(days=7), 10, 12, title="Python · Essentials 1")
    all_day = _event(NEXT_MONDAY, 0, 1, title="Python day", all_day=True)
    assert minutes_in_calendar([lesson, week_after, all_day], "Competenze", NEXT_MONDAY) == 120
    assert minutes_in_calendar([lesson], "Betsy", NEXT_MONDAY) == 0


def test_an_empty_week_gets_every_budget_in_full_before_the_other_tasks():
    plan = plan_week(_her_tasks(), [], date(2026, 12, 6), keep_working=False)
    budgets = dict(DEFAULT_BUDGETS)
    assert _minutes(plan["blocks"], "betsy") == budgets["Betsy"] * 60
    assert _minutes(plan["blocks"], "amexio") == budgets["AMEXIO"] * 60
    # Its only task is estimated 6 h: once covered, the task is done and
    # Competenze stops there (not short: there is no more Competenze work).
    assert _minutes(plan["blocks"], "competenze") == 6 * 60 < budgets["Competenze"] * 60
    assert plan["short"] == [] and plan["unplaced"] == []
    assert all(b.end - b.start <= timedelta(minutes=PROJECT_BLOCK_MINUTES) for b in plan["blocks"])


def test_a_day_is_filled_before_the_next_one_is_used():
    """Her 3 Dec: Betsy on Wednesday and Friday, Wednesday ending at 16:45 —
    "insensato". Wednesday afternoon is free until 20:00, so both Betsy
    blocks go there and Friday stays free."""
    wednesday, friday = date(2026, 12, 9), date(2026, 12, 11)
    full = [_event(NEXT_MONDAY, 9, 20), _event(NEXT_MONDAY + timedelta(days=1), 9, 20),
            _event(wednesday, 9, 13), _event(date(2026, 12, 10), 9, 20)]
    plan = plan_week([_task("g02", title="Betsy · G02")], full, date(2026, 12, 6), budgets=(("Betsy", 4),), keep_working=False)
    assert [(b.start.date(), b.start.hour, b.end.hour) for b in plan["blocks"]] == [
        (wednesday, 13, 15), (wednesday, 15, 17)]
    assert all(b.start.date() != friday for b in plan["blocks"])


def test_in_a_lesson_only_university_tasks_and_one_hour_stays_free():
    """Her planner rules (3 Dec): during a lesson only University tasks
    (AMEXIO, Betsy), never the others, and at least one hour left free."""
    lesson = Event(calendar="Università", title="Applied GenAI", start=_at(NEXT_MONDAY, 9, 30), end=_at(NEXT_MONDAY, 12))
    betsy = Task(id="g02", title="Betsy · G02", status="Not Started", area="University")
    plan = plan_week([betsy], [lesson], date(2026, 12, 6), budgets=(("Betsy", 2),), keep_working=False)
    first = plan["blocks"][0]
    assert (first.start.hour, first.start.minute, first.end.hour, first.end.minute) == (10, 0, 11, 0)  # 12:00 minus 1 h
    python = Task(id="py", title="Python · Essentials 2", status="Not Started", area="Carriera / ICT")
    plan = plan_week([python], [lesson], date(2026, 12, 6), budgets=(("Competenze", 1),), keep_working=False)
    assert [(b.start.hour, b.start.minute) for b in plan["blocks"]] == [(12, 0)]  # never during the lesson
    dani = Task(id="d", title="D2-103 — Calendario", status="Not Started", area="University")
    plan = plan_week([dani], [lesson], date(2026, 12, 6), budgets=(), keep_working=False)
    assert [(b.start.hour, b.start.minute) for b in plan["blocks"]] == [(12, 0)]  # "a tempo perso": not in lessons


def test_a_day_out_in_the_university_calendar_stays_busy():
    utrecht = Event(calendar="Università", title="utrecht", start=_at(NEXT_MONDAY, 9), end=_at(NEXT_MONDAY, 20, 15))
    betsy = Task(id="g02", title="Betsy · G02", status="Not Started", area="University")
    plan = plan_week([betsy], [utrecht], date(2026, 12, 6), budgets=(("Betsy", 2),), keep_working=False)
    assert all(b.start.date() != NEXT_MONDAY for b in plan["blocks"])


def test_saturday_only_when_monday_to_friday_are_full():
    saturday = date(2026, 12, 12)
    plan = plan_week(_her_tasks(), [], date(2026, 12, 6), keep_working=False)  # an empty week: 19 h fit before Saturday
    assert all(b.start.date() != saturday for b in plan["blocks"])
    full = [_event(NEXT_MONDAY + timedelta(days=n), 9, 20) for n in range(5)]
    plan = plan_week(_her_tasks(), full, date(2026, 12, 6), keep_working=False)
    on_saturday = [b for b in plan["blocks"] if b.start.date() == saturday]
    assert on_saturday and all(b.task_id not in ("dani", "salute") for b in on_saturday)
    small = plan_week(_her_tasks(), full, date(2026, 12, 6), budgets=(("Betsy", 2),), keep_working=False)
    # Saturday has room after 2 h of Betsy, but the tasks outside the budgets never go there.
    assert {"dani", "salute"} <= {t.id for t in small["unplaced"]}
    assert all("betsy" in b.title.casefold() for b in small["blocks"])


def test_tasks_of_no_project_only_get_the_time_left_after_the_budgets():
    # Tuesday to Saturday full; Monday has 10 h free but the 7 h daily cap,
    # exactly the three budgets below. The Dani task is first in the order,
    # but it gets nothing.
    days = [date(2026, 12, d) for d in range(7, 13)]
    events = [_event(day, 9, 20) for day in days[1:]] + [_event(days[0], 9, 10)]
    plan = plan_week(_her_tasks(), events, date(2026, 12, 6),
                     budgets=(("Competenze", 3), ("AMEXIO", 2), ("Betsy", 2)))
    assert _minutes(plan["blocks"], "competenze") == 3 * 60
    assert not [b for b in plan["blocks"] if b.task_id in ("dani", "salute")]
    assert [t.id for t in plan["unplaced"]] == ["dani", "salute"]


def test_a_week_too_full_reports_what_is_short_and_competenze_goes_first():
    days = [date(2026, 12, d) for d in range(7, 13)]
    events = [_event(day, 9, 18) for day in days]  # 18:00–20:00 free: 2 h a day, 12 h in all
    plan = plan_week(_her_tasks(), events, date(2026, 12, 6), keep_working=False)
    assert _minutes(plan["blocks"], "competenze") == 6 * 60  # its whole estimate
    short = {row["project"]: row["minutes"] for row in plan["short"]}
    # 12 h free: 6 to Competenze (its estimate), 6 to AMEXIO, nothing left for Betsy.
    assert short == {"Betsy": 6 * 60}


def test_hours_already_in_the_calendar_lower_the_budget():
    lessons = [_event(NEXT_MONDAY + timedelta(days=n), 10, 12, title="Python · Essentials 1") for n in range(3)]
    lessons.append(_event(NEXT_MONDAY + timedelta(days=4), 10, 11, title="Python · Essentials 1"))  # 7 h
    plan = plan_week(_her_tasks(), lessons, date(2026, 12, 6), keep_working=False)
    assert _minutes(plan["blocks"], "competenze") == 0


def test_a_project_without_open_tasks_gets_no_block_and_is_not_short():
    plan = plan_week([_task("g01", title="Betsy · G01")], [], date(2026, 12, 6), keep_working=False)
    assert {b.title for b in plan["blocks"]} == {"Betsy · G01"}
    assert plan["short"] == []


def test_a_task_with_an_estimate_gives_way_to_the_next_of_its_project():
    tasks = [_task("a", minutes=120, title="AMEXIO · a"), _task("b", title="AMEXIO · b")]
    plan = plan_week(tasks, [], date(2026, 12, 6), budgets=(("AMEXIO", 6),), keep_working=False)
    assert [b.task_id for b in plan["blocks"]] == ["a", "b", "b"]


def test_the_week_plan_never_uses_sunday_and_keeps_the_shift_rule():
    shift = _event(NEXT_MONDAY, 17, 22, calendar="lavoro")
    plan = plan_week(_her_tasks(), [shift], date(2026, 12, 6))
    assert all(b.start.weekday() != 6 for b in plan["blocks"])
    assert all(b.end.hour <= SHIFT_END_HOUR for b in plan["blocks"] if b.start.date() == NEXT_MONDAY)


def test_her_week_of_7_december_gets_betsy_and_amexio():
    """Her screenshots of 3 Dec. First: next week had only Dani, Salute and
    Meal prep blocks. Then, after the budgets: G01 (due Saturday 5) planned
    next week instead of G02, and BE-17b planned twice although "AMEXIO a
    lezione · BE-17b" is already on Monday morning. Her calendar of 7–12 Dec,
    planned on Thursday 3 Dec at 16:00."""
    def ev(day, h1, m1, h2, m2, title):
        d = date(2026, 12, day)
        return Event(calendar="c", title=title, start=_at(d, h1, m1), end=_at(d, h2, m2))

    events = [
        ev(7, 9, 0, 12, 0, "Applied GenAI"), ev(7, 10, 0, 12, 0, "AMEXIO a lezione · BE-17b · prova di integrazione"),
        ev(7, 12, 30, 13, 30, "Python · Essentials 1"),
        ev(7, 14, 0, 15, 30, "MG · meeting"), ev(7, 15, 30, 17, 30, "Candidature"), ev(7, 20, 0, 21, 0, "Zumba"),
        ev(8, 7, 30, 9, 0, "Gambe"), ev(8, 9, 30, 11, 30, "Python · Essentials 1"), ev(8, 13, 0, 16, 0, "Applied GenAI"),
        ev(9, 7, 30, 9, 0, "Upper body"), ev(9, 9, 30, 11, 30, "Python · Essentials 1"),
        ev(9, 11, 45, 12, 45, "Python · Essentials 1"), ev(9, 19, 30, 20, 30, "Step in palestra"),
        ev(10, 9, 0, 20, 15, "utrecht"),
        ev(11, 7, 30, 9, 0, "Gambe"), ev(11, 9, 30, 10, 30, "Python · Essentials 1"),
        ev(11, 13, 0, 16, 0, "Applied GenAI"), ev(11, 19, 0, 20, 0, "zumba"),
        ev(12, 7, 30, 9, 0, "Upper body"), ev(12, 11, 15, 12, 15, "budget"), ev(12, 12, 30, 13, 30, "Belgio"),
        ev(12, 13, 45, 14, 45, "Lavatrici + colazione"),
        Event(calendar="lavoro", title="Werken bij Arizona", start=_at(date(2026, 12, 13), 10), end=_at(date(2026, 12, 13), 20)),
    ]
    tasks = [
        _task("dani", title="D2-103 — Calendario: tasks"),
        Task(id="g01", title="Betsy · G01 One agent", status="In Progress", deadline=date(2026, 12, 5)),
        _task("comp", minutes=6 * 60, title="Misurazione competenze AI Engineer"),
        Task(id="g02", title="Betsy · G02 MCP + RAG", status="Not Started", deadline=date(2026, 12, 12)),
        _task("be17", title="BE-17b · AMEXIO · Integrare con la piattaforma di Robin"),
        _task("db05", title="DB-05 · AMEXIO · Integrare la dashboard di Mike"),
        _task("salute", title="D2-109 — Salute: Fitbit"),
    ]
    now_gone = Event(calendar="", title="(already past)", start=_at(THURSDAY, 0), end=_at(THURSDAY, 16))
    plan = plan_week(tasks, events + [now_gone], THURSDAY)
    next_week = [b for b in plan["blocks"] if b.start.date() >= NEXT_MONDAY]
    assert {b.task_id for b in next_week if "betsy" in b.title.casefold()} == {"g02"}  # G01 is due Saturday 5
    assert all(b.start.date() <= date(2026, 12, 5) for b in plan["blocks"] if b.task_id == "g01")
    assert "be17" not in {b.task_id for b in next_week}  # already on Monday morning
    assert {b.task_id for b in next_week if "amexio" in b.title.casefold()} == {"db05"}
    assert _minutes(plan["blocks"], "betsy", NEXT_MONDAY) >= 6 * 60  # a floor: her free time keeps going to the projects
    assert _minutes(plan["blocks"], "amexio", NEXT_MONDAY) >= 3 * 60
    assert all(b.end - b.start >= timedelta(minutes=60) for b in next_week if b.task_id in ("g02", "db05"))
    # The Dani and Salute steps are the last thing: the projects still have open work.
    assert {t.id for t in plan["unplaced"]} == {"dani", "salute"}
    assert not [b for b in next_week if b.start.weekday() == 5]  # Saturday free: Monday to Friday were enough


def test_a_task_already_in_the_week_is_not_planned_again_and_an_estimate_keeps_the_rest():
    lesson = _event(NEXT_MONDAY, 10, 12, title="AMEXIO a lezione · BE-17b · prova")
    tasks = [_task("be17", title="BE-17b · AMEXIO · Robin"), _task("ax", minutes=180, title="AX-070 · AMEXIO · case")]
    tasks_events = [lesson, _event(NEXT_MONDAY + timedelta(days=1), 10, 12, title="AX-070 · AMEXIO")]
    plan = plan_week(tasks, tasks_events, date(2026, 12, 6), budgets=(("AMEXIO", 8),), keep_working=False)
    assert "be17" not in {b.task_id for b in plan["blocks"]}
    assert _minutes([b for b in plan["blocks"] if b.task_id == "ax"], "amexio") >= 60  # 3 h minus 2 h in calendar


def test_free_time_keeps_going_to_the_projects_and_the_rest_comes_last():
    """Her 3 Dec: "se ho del tempo libero vado avanti a lavorare su competenze,
    Betsy e AMEXIO; tutto il resto in fondo". The budgets are a floor."""
    plan = plan_week(_her_tasks(), [], date(2026, 12, 6))
    assert _minutes(plan["blocks"], "betsy") > 6 * 60
    assert {t.id for t in plan["unplaced"]} == {"dani", "salute"}
    assert all(b.start.weekday() != 5 for b in plan["blocks"])  # the extra hours never take Saturday


def test_the_rest_gets_time_once_the_projects_have_no_open_work():
    tasks = [_task("dani", title="D2-103 — Calendario"), _task("g", minutes=120, title="Betsy · G02")]
    plan = plan_week(tasks, [], date(2026, 12, 6), budgets=(("Betsy", 6),))
    assert [b.task_id for b in plan["blocks"]] == ["g", "dani"]  # G02's 2 h, then Dani


def test_a_late_task_is_still_planned_when_its_project_has_nothing_else():
    late = Task(id="g01", title="Betsy · G01", status="In Progress", deadline=date(2026, 12, 5))
    plan = plan_week([late], [], date(2026, 12, 6))
    assert {b.task_id for b in plan["blocks"]} == {"g01"}


def test_less_than_an_hour_left_of_a_budget_is_no_block_and_not_short():
    lesson = _event(NEXT_MONDAY, 10, 12, title="Betsy · lettura")
    plan = plan_week([_task("g", title="Betsy · G02")], [lesson, _event(NEXT_MONDAY, 13, 16, title="Betsy · altro")],
                     date(2026, 12, 6), budgets=(("Betsy", 5.5),), keep_working=False)
    assert plan["blocks"] == [] and plan["short"] == []


# --- D2-117: the steps of a project in roadmap order ---------------------------------


def test_inside_a_project_the_steps_follow_the_roadmap_order():
    """Her planner rules: "si anticipa, mai si salta un passo". The priority
    puts BE-17b first, but "Chiudere il case model v2" is step 1 of AMEXIO."""
    tasks = [
        Task(id="be17", title="BE-17b · AMEXIO · Robin", status="Not Started", order=3),
        Task(id="loose", title="AMEXIO · senza ordine", status="Not Started"),
        Task(id="case", title="AMEXIO · Chiudere il case model v2", status="In Progress", order=1, duration_minutes=120),
    ]
    plan = plan_week(tasks, [], date(2026, 12, 6), budgets=(("AMEXIO", 4),), keep_working=False)
    assert [b.task_id for b in plan["blocks"]] == ["case", "be17"]  # step 1, then step 3; no Ordine goes last


# --- D2-116: Rud on Tuesday, Betsy ready before it -------------------------------------

from planner import WEEKLY_ANCHORS as REAL_ANCHORS, anchor_events  # noqa: E402

RUD = REAL_ANCHORS[0]


def test_rud_is_on_tuesday_1330_to_1415_until_15_january():
    tuesday, last, after = date(2026, 12, 8), date(2027, 1, 12), date(2027, 1, 19)
    [rud] = anchor_events([NEXT_MONDAY, tuesday], (RUD,))
    assert (rud.start, rud.end) == (_at(tuesday, 13, 30), _at(tuesday, 14, 15))
    assert len(anchor_events([last], (RUD,))) == 1 and anchor_events([after], (RUD,)) == []


def test_no_block_over_rud_and_betsy_goes_first_on_the_days_before():
    tasks = [_task("py", title="Python · Essentials 2"), _task("g02", title="Betsy · G02")]
    plan = plan_week(tasks, [], date(2026, 12, 6), budgets=(("Competenze", 2), ("Betsy", 2)),
                     keep_working=False, anchors=(RUD,))
    monday = [b.task_id for b in plan["blocks"] if b.start.date() == NEXT_MONDAY]
    assert monday == ["g02", "py"]  # Betsy's turn first: Rud is tomorrow
    without = plan_week(tasks, [], date(2026, 12, 6), budgets=(("Competenze", 2), ("Betsy", 2)),
                        keep_working=False, anchors=())
    assert [b.task_id for b in without["blocks"]][:2] == ["py", "g02"]  # the usual order
    full = plan_week(tasks, [], date(2026, 12, 6), anchors=(RUD,))
    tuesday_rud = (_at(date(2026, 12, 8), 13, 30), _at(date(2026, 12, 8), 14, 15))
    assert not [b for b in full["blocks"] if b.start < tuesday_rud[1] and b.end > tuesday_rud[0]]


# --- D2-122: the estimates learn from her real times ----------------------------------


def test_an_estimate_is_multiplied_by_its_project_ratio():
    tasks = [_task("a", minutes=120, title="AMEXIO · a"), _task("b", minutes=120, title="AMEXIO · b")]
    plan = plan_week(tasks, [], date(2026, 12, 6), budgets=(("AMEXIO", 4),), keep_working=False,
                     ratios={"AMEXIO": 2.0})
    assert [b.task_id for b in plan["blocks"]] == ["a", "a"]  # a really takes 4 h: b waits
    same = plan_week(tasks, [], date(2026, 12, 6), budgets=(("AMEXIO", 4),), keep_working=False,
                     ratios={"Betsy": 2.0})
    assert [b.task_id for b in same["blocks"]] == ["a", "b"]  # another project's ratio changes nothing



# --- D2-123: a task's sub-phases from its Notion page, and its Earliest Start ----------

from models import Step  # noqa: E402

G02_STEPS = [Step(text="Studio: host, client e server MCP"), Step(text="Spiegazione a voce"),
             Step(text="Build: piccolo server MCP"), Step(text="Build: knowledge base fornitori"),
             Step(text="Test verdi, evidence salvata"), Step(text="Gate + Decision Log")]


def test_the_blocks_follow_the_open_sub_phases_and_building_weighs_double():
    """Her 3 Dec: "dividimi Betsy G02 in studio e building; ci metterò più
    tempo a costruire". 12 h over weights 1+1+2+2+2+2 = 10: 72 min per study
    step, 144 per building step, in quarters of an hour (6 Dec): 75 and 150, a
    building step placed as two blocks of 75 (no 30-minute scrap)."""
    g02 = Task(id="g02", title="Betsy · G02 MCP + RAG", status="Not Started", duration_minutes=720,
               steps=G02_STEPS, goal="MCP e permessi")
    plan = plan_week([g02], [], date(2026, 12, 6), budgets=(("Betsy", 12),), keep_working=False)
    steps = [(b.step, int((b.end - b.start).total_seconds() // 60)) for b in plan["blocks"]]
    assert steps[:4] == [("Studio: host, client e server MCP", 75), ("Spiegazione a voce", 75),
                         ("Build: piccolo server MCP", 75), ("Build: piccolo server MCP", 75)]
    assert all(minutes >= 60 for _, minutes in steps)
    assert plan["blocks"][0].title == "Betsy · G02 MCP + RAG — Studio: host, client e server MCP"
    assert plan["blocks"][0].goal == "MCP e permessi"
    assert 720 - 60 < sum(m for _, m in steps) <= 720  # the 12 h budget is the limit
    assert all(b.start.minute % 15 == 0 and b.end.minute % 15 == 0 for b in plan["blocks"])


def test_a_ticked_sub_phase_is_skipped_and_its_share_is_not_planned():
    done = [step.model_copy(update={"done": True}) for step in G02_STEPS[:2]] + G02_STEPS[2:]
    g02 = Task(id="g02", title="Betsy · G02", status="In Progress", duration_minutes=720, steps=done)
    plan = plan_week([g02], [], date(2026, 12, 6), budgets=(("Betsy", 12),), keep_working=False)
    assert plan["blocks"][0].step == "Build: piccolo server MCP"
    assert sum(int((b.end - b.start).total_seconds() // 60) for b in plan["blocks"]) == 750 - 150


def test_no_block_before_the_earliest_start():
    g02 = Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=120,
               earliest_start=date(2026, 12, 8))
    plan = plan_week([g02], [], date(2026, 12, 6), budgets=(("Betsy", 2),), keep_working=False)
    assert [b.start.date() for b in plan["blocks"]] == [date(2026, 12, 8)]


def test_sub_phases_with_less_than_an_hour_are_joined_never_a_30_minute_scrap():
    """Her 6 Dec screenshot: G01 "— 5" 12:00–12:30 and "— 6" 14:00–14:30. Four
    steps of 30 minutes become two blocks of an hour, each naming both steps."""
    steps = [Step(text=f"{n} · passo") for n in range(1, 5)]
    g01 = Task(id="g01", title="Betsy · G01", status="In Progress", duration_minutes=120, steps=steps)
    plan = plan_week([g01], [], date(2026, 12, 6), budgets=(("Betsy", 2),), keep_working=False)
    assert [(b.step, int((b.end - b.start).total_seconds() // 60)) for b in plan["blocks"]] == [
        ("1 · passo", 60), ("3 · passo", 60)]
    assert plan["blocks"][0].title == "Betsy · G01 — 1 · passo + 2 · passo"


def test_a_short_last_sub_phase_goes_with_the_one_before():
    steps = [Step(text=name) for name in ("a", "b", "c")]
    g01 = Task(id="g01", title="Betsy · G01", status="In Progress", duration_minutes=90, steps=steps)
    plan = plan_week([g01], [], date(2026, 12, 6), budgets=(("Betsy", 2),), keep_working=False)
    assert [(b.title, int((b.end - b.start).total_seconds() // 60)) for b in plan["blocks"]] == [
        ("Betsy · G01 — a + b + c", 90)]


def test_after_an_event_that_ends_at_14_36_the_free_time_starts_at_14_45():
    """Her 6 Dec screenshot: a block 14:36–16:00 glued to an old 13:00–14:36 block."""
    old = Event(calendar="studio", title="Betsy · G02", start=_at(MONDAY, 13), end=_at(MONDAY, 14, 36))
    assert (_at(MONDAY, 14, 45), _at(MONDAY, END_HOUR)) in free_slots(MONDAY, [old])



# --- D2-126: light days ---------------------------------------------------------------

def test_on_a_light_day_high_focus_moves_to_another_day_and_the_day_keeps_a_margin():
    """Her 3 Dec: "le spostiamo a un altro giorno". Monday 7 Dec is a light day."""
    focus = Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=600, energy="High Focus")
    light = Task(id="be", title="AMEXIO · BE-18 slide", status="Not Started", duration_minutes=600, energy="Low")
    medium = Task(id="py", title="Competenze · Python", status="Not Started", duration_minutes=600)  # no level: Medium
    plan = plan_week([focus, light, medium], [], date(2026, 12, 6), weeks=2, light_days={date(2026, 12, 7)},
                     budgets=(("Competenze", 7), ("AMEXIO", 6), ("Betsy", 6)))
    monday = [b for b in plan["blocks"] if b.start.date() == date(2026, 12, 7)]
    assert {b.task_id for b in monday} == {"be", "py"}  # no High Focus on the light day
    assert sum(int((b.end - b.start).total_seconds() // 60) for b in monday) <= 5 * 60
    assert min(b.start.date() for b in plan["blocks"] if b.task_id == "g02") == date(2026, 12, 8)
