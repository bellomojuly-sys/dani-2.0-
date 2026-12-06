"""D2-130: the planner's edges that mutation testing found unchecked.

Each test names one rule of the planner and fails if one line of it changes.
"""

from datetime import date, datetime, timedelta

from models import AMSTERDAM, Event, Step, Task
from planner import (MAX_MINUTES_PER_DAY, _still_to_plan, _take, _turns, anchor_events, free_slots, is_lesson,
                     lesson_slots, plan_week, planning_days)

MONDAY = date(2026, 12, 7)


def at(day, hour, minute=0):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=AMSTERDAM)


def event(title, start, end, calendar="personale"):
    return Event(calendar=calendar, title=title, start=start, end=end)


def task(title, minutes=None, **extra):
    return Task(id=title, title=title, status="Not Started", duration_minutes=minutes, **extra)


# --- free time --------------------------------------------------------------------------

def test_a_gap_of_exactly_thirty_minutes_is_offered_and_so_is_the_last_half_hour():
    events = [event("A", at(MONDAY, 10), at(MONDAY, 12)), event("B", at(MONDAY, 12, 30), at(MONDAY, 19, 30))]
    assert free_slots(MONDAY, events) == [(at(MONDAY, 12), at(MONDAY, 12, 30)), (at(MONDAY, 19, 30), at(MONDAY, 20))]


def test_a_lesson_is_a_university_event_of_up_to_six_hours():
    lesson = event("Lezione", at(MONDAY, 9), at(MONDAY, 15), calendar="Università")
    assert is_lesson(lesson)  # exactly six hours
    assert not is_lesson(event("Gita", at(MONDAY, 9), at(MONDAY, 15, 1), calendar="Università"))
    assert not is_lesson(event("Medico", at(MONDAY, 9), at(MONDAY, 10)))


def test_thirty_minutes_inside_a_lesson_are_usable():
    lesson = event("Lezione", at(MONDAY, 10), at(MONDAY, 11, 30), calendar="Università")  # 1h30 minus the free hour
    assert lesson_slots(MONDAY, [lesson]) == [(at(MONDAY, 10), at(MONDAY, 10, 30))]


# --- weekly anchors and turns --------------------------------------------------------------

ANCHOR = {"title": "Rud · Betsy", "project": "Betsy", "weekday": 1, "start": datetime.min.time().replace(hour=13),
          "end": datetime.min.time().replace(hour=14), "until": MONDAY + timedelta(days=1)}
BUDGETS = (("Competenze", 7), ("AMEXIO", 6), ("Betsy", 6))


def test_an_anchor_counts_on_its_last_day_and_puts_its_project_first_that_day_and_before():
    tuesday = MONDAY + timedelta(days=1)
    assert [e.start.date() for e in anchor_events([tuesday, tuesday + timedelta(days=7)], [ANCHOR])] == [tuesday]
    assert [p for p, _ in _turns(BUDGETS, tuesday, [ANCHOR])][0] == "Betsy"  # the anchor day itself
    assert [p for p, _ in _turns(BUDGETS, MONDAY, [ANCHOR])][0] == "Betsy"
    assert [p for p, _ in _turns(BUDGETS, tuesday + timedelta(days=1), [ANCHOR])][0] == "Competenze"  # after it
    late = {**ANCHOR, "until": MONDAY}  # the anchor of this Tuesday is already over
    assert [p for p, _ in _turns(BUDGETS, MONDAY, [late])][0] == "Competenze"
    friday = {**ANCHOR, "weekday": 4, "until": MONDAY + timedelta(days=4)}
    assert [p for p, _ in _turns(BUDGETS, MONDAY + timedelta(days=2), [friday])][0] == "Betsy"


def test_the_number_of_weeks_asked_is_the_number_planned():
    assert planning_days(MONDAY, 1) == [MONDAY + timedelta(days=n) for n in range(6)]


# --- taking a slot -------------------------------------------------------------------------

def test_a_too_short_slot_is_skipped_and_a_leftover_of_thirty_minutes_stays():
    slots = [(at(MONDAY, 10), at(MONDAY, 10, 40)), (at(MONDAY, 14), at(MONDAY, 15, 30))]
    assert _take(slots, 60, 60) == (at(MONDAY, 14), at(MONDAY, 15))
    assert slots == [(at(MONDAY, 10), at(MONDAY, 10, 40)), (at(MONDAY, 15), at(MONDAY, 15, 30))]


# --- what is still to plan -----------------------------------------------------------------

def test_what_the_calendar_covers_is_taken_from_the_estimate_and_then_from_the_first_steps():
    block = event("AMEXIO · AMX-09", at(MONDAY, 10), at(MONDAY, 11))
    assert _still_to_plan([task("AMEXIO AMX-09", 60)], [block]) == []  # covered exactly
    assert _still_to_plan([task("AMEXIO AMX-09", 61)], [block])[0][1] == 1
    steps = [Step(text="Studio a"), Step(text="Studio b"), Step(text="Studio c")]
    two = [block, event("AMX-09 bis", at(MONDAY, 12), at(MONDAY, 13, 30))]
    left = _still_to_plan([task("AMEXIO AMX-09", 180, steps=steps)], two)  # 150 covered of 3 × 60
    assert [(minutes, step) for _, minutes, step in left] == [(30, "Studio c")]
    exact = _still_to_plan([task("AMEXIO AMX-09", 120, steps=steps[:2])], [block])
    assert [(minutes, step) for _, minutes, step in exact] == [(60, "Studio b")]
    no_estimate = _still_to_plan([task("AMEXIO AMX-10", steps=[Step(text="a", done=True), Step(text="b")])], [])
    assert no_estimate[0][2] == "b"


# --- plan_week -----------------------------------------------------------------------------

def test_a_project_with_nothing_to_do_does_not_stop_the_others_and_a_day_holds_at_most_seven_hours():
    plan = plan_week([task("AMEXIO AMX-09", 50 * 60), task("Betsy G02", 50 * 60)], [], MONDAY, anchors=(), weeks=1)
    per_day = {}
    for block in plan["blocks"]:
        per_day[block.start.date()] = per_day.get(block.start.date(), 0) + (block.end - block.start).seconds // 60
    assert per_day[MONDAY] == MAX_MINUTES_PER_DAY and max(per_day.values()) == MAX_MINUTES_PER_DAY


def test_only_this_weeks_calendar_counts_for_a_task_without_an_estimate():
    named_next_monday = event("AMEXIO AMX-11", at(MONDAY + timedelta(days=7), 10), at(MONDAY + timedelta(days=7), 11))
    plan = plan_week([task("AMEXIO AMX-11")], [named_next_monday], MONDAY, anchors=(), weeks=1, keep_working=False)
    assert plan["blocks"] and plan["blocks"][0].start.date() == MONDAY
    named_this_monday = event("AMEXIO AMX-11", at(MONDAY, 8), at(MONDAY, 9))
    plan = plan_week([task("AMEXIO AMX-11")], [named_this_monday], MONDAY, anchors=(), weeks=1, keep_working=False)
    assert plan["blocks"] == []


def test_a_light_day_keeps_two_hours_free_and_takes_no_high_focus_work():
    work = [task("AMEXIO AMX-09", 50 * 60), task("Betsy G02", 50 * 60, energy="High Focus")]
    plan = plan_week(work, [], MONDAY, anchors=(), weeks=1, light_days={MONDAY})
    monday = [block for block in plan["blocks"] if block.start.date() == MONDAY]
    assert sum((b.end - b.start).seconds // 60 for b in monday) == MAX_MINUTES_PER_DAY - 120
    assert all(not block.title.startswith("Betsy") for block in monday)


def test_a_small_task_can_start_on_its_earliest_day():
    wednesday = MONDAY + timedelta(days=2)
    plan = plan_week([task("Spesa", 60, earliest_start=wednesday)], [], MONDAY, anchors=(), weeks=1)
    assert plan["blocks"][0].start.date() == wednesday


def test_the_week_budget_is_counted_in_the_week_of_monday_only():
    sunday_before = event("AMEXIO AMX-09", at(MONDAY - timedelta(days=1), 10), at(MONDAY - timedelta(days=1), 16))
    plan = plan_week([task("AMEXIO AMX-09", 50 * 60)], [sunday_before], MONDAY, anchors=(), weeks=1,
                     keep_working=False)
    assert sum((b.end - b.start).seconds // 60 for b in plan["blocks"]) == 6 * 60  # the full AMEXIO budget
    tuesday = MONDAY + timedelta(days=1)
    in_week = event("AMEXIO AMX-09", at(tuesday, 10), at(tuesday, 12))  # two hours already in the calendar
    plan = plan_week([task("AMEXIO AMX-09", 50 * 60)], [in_week], MONDAY, anchors=(), weeks=1, keep_working=False)
    assert sum((b.end - b.start).seconds // 60 for b in plan["blocks"]) == 4 * 60


# --- plan_week: scraps of a step, the short list, the small tasks -----------------------------

def _amexio_minutes(minutes, **extra):
    plan = plan_week([task("AMEXIO AMX-09", minutes)], [], MONDAY, budgets=(("AMEXIO", 40),), anchors=(), weeks=1,
                     keep_working=False, **extra)
    return [(b.end - b.start).seconds // 60 for b in plan["blocks"]]


def test_no_scrap_of_a_step_under_an_hour():
    assert _amexio_minutes(144) == [72, 72]  # not 120 + 24
    assert _amexio_minutes(180) == [120, 60]  # exactly an hour left is a block
    assert _amexio_minutes(121) == [60, 61]  # not 120 + 1


def test_a_budget_that_does_not_fit_is_listed_as_short_down_to_one_hour():
    busy = [event("Pieno", at(MONDAY + timedelta(days=n), 10), at(MONDAY + timedelta(days=n), 20)) for n in range(6)]
    plan = plan_week([task("AMEXIO AMX-09", 600)], busy, MONDAY, budgets=(("AMEXIO", 1),), anchors=(), weeks=1,
                     keep_working=False)
    assert plan["short"] == [{"week": MONDAY, "project": "AMEXIO", "minutes": 60}]


def test_steps_with_order_zero_come_before_half():
    first = task("AMEXIO AMX-01", 60, order=0)
    second = task("AMEXIO AMX-02", 60, order=0.5)
    plan = plan_week([second, first], [], MONDAY, budgets=(("AMEXIO", 2),), anchors=(), weeks=1, keep_working=False)
    assert [b.title for b in plan["blocks"]] == ["AMEXIO AMX-01", "AMEXIO AMX-02"]


def test_a_project_that_cannot_start_or_has_no_slot_does_not_stop_the_next_one():
    waiting = task("Competenze python", 600, earliest_start=MONDAY + timedelta(days=3))
    plan = plan_week([waiting, task("AMEXIO AMX-09", 600)], [], MONDAY, anchors=(), weeks=1, keep_working=False)
    assert any(b.title.startswith("AMEXIO") and b.start.date() == MONDAY for b in plan["blocks"])
    # Monday is all lesson: only a University task may go in it, and the first project in turn has none.
    lesson = event("Lezione", at(MONDAY, 10), at(MONDAY, 16), calendar="Università")
    rest = [event("Pieno", at(MONDAY, 16), at(MONDAY, 20))]
    plan = plan_week([task("Competenze python", 600), task("AMEXIO AMX-09", 600, area="University")],
                     [lesson] + rest, MONDAY, anchors=(), weeks=1, keep_working=False)
    assert [b.title for b in plan["blocks"] if b.start.date() == MONDAY] != []


def test_small_tasks_fill_a_day_up_to_seven_hours_and_never_a_light_day_beyond_its_cap():
    small = [task(f"Spesa {n}", 180) for n in range(3)]
    plan = plan_week(small, [], MONDAY, anchors=(), weeks=1)
    assert [b.start.date() for b in plan["blocks"]] == [MONDAY, MONDAY, MONDAY + timedelta(days=1)]
    whole = plan_week([task("Trasloco", MAX_MINUTES_PER_DAY)], [], MONDAY, anchors=(), weeks=1)
    assert whole["blocks"][0].start.date() == MONDAY  # exactly seven hours still fit
    light = plan_week([task("Trasloco", 6 * 60)], [], MONDAY, anchors=(), weeks=1, light_days={MONDAY})
    assert light["blocks"][0].start.date() == MONDAY + timedelta(days=1)
    focus = plan_week([task("Tesi", 60, energy="High Focus")], [], MONDAY, anchors=(), weeks=1, light_days={MONDAY})
    assert focus["blocks"][0].start.date() == MONDAY + timedelta(days=1)


def test_an_odd_estimate_is_split_in_whole_minutes():
    plan = plan_week([task("AMEXIO AMX-09", 145)], [], MONDAY, budgets=(("AMEXIO", 40),), anchors=(), weeks=1,
                     keep_working=False)
    assert [(b.start, b.end) for b in plan["blocks"]][0] == (at(MONDAY, 10), at(MONDAY, 11, 12))
