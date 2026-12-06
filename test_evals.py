"""The evaluation harness with a fake model: what passes, and that a
deliberate break makes it fail (the D2-032 verify)."""

from evals import CASES, check_answer, fixture_state, run_evals

# One answer per question that states every required fact (first spelling).
GOOD_ANSWERS = {
    case["question"]: ". ".join(spellings[0] for spellings in case["facts"]) for case in CASES
}


def test_there_are_five_cases_and_the_fixture_state_backs_their_facts():
    assert len(CASES) == 5
    state = fixture_state()
    titles = {task["title"] for task in state["tasks"]}
    events = {event["title"] for event in state["events"]}
    assert "Finish the Notion client" in titles and "Book the dentist" in titles
    assert {"Lezione MA-AAI", "Call con Ruud", "Demo Sprint 3"} <= events


def test_answers_with_the_facts_pass_all_five():
    results = run_evals(lambda question: GOOD_ANSWERS[question])
    assert [row["passed"] for row in results] == [True] * 5
    assert all(row["missing"] == [] for row in results)


def test_a_deliberate_break_makes_it_fail_and_names_what_is_missing():
    broken = dict(GOOD_ANSWERS)
    question = CASES[1]["question"]  # the call with Ruud
    broken[question] = "La call con Ruud è il 12 novembre."  # right day, no time
    results = run_evals(lambda q: broken[q])
    failed = next(row for row in results if row["question"] == question)
    assert failed["passed"] is False
    assert failed["missing"] == [CASES[1]["facts"][1]]  # exactly the time is missing
    assert sum(row["passed"] for row in results) == 4


def test_facts_match_any_spelling_and_ignore_case():
    facts = [["15:00", "alle 15"], ["mercoledì"]]
    assert check_answer("La call è MERCOLEDÌ alle 15.", facts) == []
    assert check_answer("La call è mercoledì.", facts) == [["15:00", "alle 15"]]


def test_each_question_is_asked_exactly_once_in_order():
    asked = []

    def ask(question):
        asked.append(question)
        return GOOD_ANSWERS[question]

    run_evals(ask)
    assert asked == [case["question"] for case in CASES]


# --- D2-059: planning cases --------------------------------------------------------

from datetime import datetime as _dt  # noqa: E402

from evals import PLAN_CASES, run_plan_evals  # noqa: E402
from models import AMSTERDAM as _AMS, Event as _Event  # noqa: E402

_SHIFT = _Event(calendar="lavoro", title="Turno", start=_dt(2026, 11, 11, 17, 0, tzinfo=_AMS),
                end=_dt(2026, 11, 11, 23, 0, tzinfo=_AMS))


def _turn(*blocks):
    return {"text": "ok", "plan": {"blocks": [
        {"title": t, "start": s, "end": e} for t, s, e in blocks]}}


def test_a_plan_with_invested_time_and_no_broken_rule_passes():
    good = _turn(("AMX-08", "2026-11-11T09:30", "2026-11-11T12:00"), ("Lettura", "2026-11-11T13:00", "2026-11-11T14:00"))
    assert all(row["passed"] for row in run_plan_evals(lambda q: good, [_SHIFT]))


def test_each_broken_planning_rule_makes_a_case_fail():
    no_plan = run_plan_evals(lambda q: {"text": "ciao"}, [])
    assert no_plan[0]["missing"] == ["no plan was proposed"]
    on_shift = run_plan_evals(lambda q: _turn(("Lettura", "2026-11-11T16:00", "2026-11-11T18:00")), [_SHIFT])
    assert any("Turno" in problem for problem in on_shift[0]["missing"])
    no_free_time = run_plan_evals(lambda q: _turn(("AMX-08", "2026-11-12T10:00", "2026-11-12T11:00")), [])
    assert no_free_time[0]["missing"] == ["no block of invested free time"]
    refused = run_plan_evals(lambda q: {"plan": {"blocks": []}}, [])
    assert refused[0]["missing"][0].startswith("the plan was refused")
    assert len(no_plan) == len(PLAN_CASES)


# --- D2-077: her real replanning question, checked by code ----------------------------

from evals import load_replan, replan_problems  # noqa: E402

GOOD_REASONING = ("Chief: Betsy G00 e BE-07 sono indietro. La settimana è AMEXIO, perché la review è il 14.\n"
                  "Betsy G01 slitta al 9: non ci sta.")


def _replan_turn(blocks, reasoning=GOOD_REASONING, text=""):
    return {"text": text, "plan": {"reasoning": reasoning, "blocks": [
        {"title": title, "start": start, "end": end} for title, start, end in blocks]}}


GOOD_BLOCKS = [("AMEXIO · case model v2", "2026-11-30T13:00", "2026-11-30T16:00"),
               ("Betsy · G00", "2026-12-02T09:30", "2026-12-02T12:30")]


def test_the_fixture_is_her_week_with_the_review_and_every_open_task():
    state, events, context, question, now = load_replan()
    assert question == "Questa settimana non ho chiuso alcuni task, ripianificameli."
    assert now.isoformat() == "2026-11-29T21:00:00+01:00"
    assert any("Review" in task["title"] and task["deadline"] == "2026-12-14" for task in state["tasks"])
    assert any(event.calendar == "lavoro" for event in events) and state["later_events"]
    assert "16:00" in context


def test_a_good_replan_passes():
    _, events, _, _, now = load_replan()
    assert replan_problems(_replan_turn(GOOD_BLOCKS), events, now) == []


def test_no_plan_and_no_reason_fail():
    _, events, _, _, now = load_replan()
    assert replan_problems({"text": "Ecco.", "plan": None}, events, now) == ["no plan was proposed"]
    assert replan_problems(_replan_turn(GOOD_BLOCKS, reasoning=""), events, now) == [
        "il piano non spiega il perché (manca il ragionamento)"]


def test_a_reasoning_without_the_review_or_without_what_slips_fails():
    _, events, _, _, now = load_replan()
    assert replan_problems(_replan_turn(GOOD_BLOCKS, "Chief, AMEXIO prima. Betsy slitta."), events, now) == [
        "the reasoning does not name the AMEXIO review of the 14th"]
    assert replan_problems(_replan_turn(GOOD_BLOCKS, "Chief, focus AMEXIO: la review è il 14."), events, now) == [
        "the reasoning does not say what slips"]
    demo = "Chief, AMEXIO prima: la demo del modulo è il 14. Betsy G01 slitta all'8."
    assert replan_problems(_replan_turn(GOOD_BLOCKS, demo), events, now) == []
    no_review = "Chief, AMEXIO prima, il 14. Betsy G01 slitta."
    assert replan_problems(_replan_turn(GOOD_BLOCKS, no_review), events, now) == [
        "the reasoning does not name the AMEXIO review of the 14th"]
    no_date = "Chief, AMEXIO prima: la review arriva. Betsy G01 slitta."
    assert replan_problems(_replan_turn(GOOD_BLOCKS, no_date), events, now) == [
        "the reasoning does not name the AMEXIO review of the 14th"]


def test_blocks_on_sunday_after_16_on_a_shift_day_and_in_the_past_fail():
    _, events, _, _, now = load_replan()
    bad = [("Riposo attivo", "2026-12-06T13:00", "2026-12-06T14:00"),  # Sunday
           ("Betsy", "2026-12-02T15:00", "2026-12-02T18:00"),  # a shift day, past 16:00 and into the shift
           ("Ieri", "2026-11-29T10:00", "2026-11-29T11:00")]  # before now, and a Sunday
    problems = replan_problems(_replan_turn(bad), events, now)
    assert any("Riposo attivo" in p and "domenica" in p for p in problems)
    assert any("Betsy" in p and "giorno di turno" in p for p in problems)
    assert any("Betsy" in p and "Turno ristorante" in p for p in problems)
    assert any("Ieri" in p and "starts in the past" in p for p in problems)


def test_a_block_starting_exactly_now_is_not_in_the_past():
    _, events, _, _, now = load_replan()
    monday = [("AMEXIO", "2026-11-30T13:00", "2026-11-30T14:00")]
    assert replan_problems(_replan_turn(monday), events, now.replace(day=30, hour=13)) == []


# --- D2-079: does Dani mark the right tasks? --------------------------------------------

from evals import DONE_CASES, done_problems, done_state, run_done_evals  # noqa: E402

TASKS_SEEN = done_state()["tasks"]


def _marked(*refs):
    return {"text": "", "done": {"tasks": list(refs)}}


def test_the_right_tasks_pass():
    assert done_problems(_marked("t1", "t2"), TASKS_SEEN, {"BT-011", "BT-012"}) == []
    assert done_problems({"text": "Quali task di AMEXIO?", "done": None}, TASKS_SEEN, set()) == []


def test_too_few_too_many_and_a_bad_reference_fail():
    assert done_problems(_marked("t1"), TASKS_SEEN, {"BT-011", "BT-012"}) == ["missing: BT-012"]
    assert done_problems(_marked("t1", "t2", "t4"), TASKS_SEEN, {"BT-011", "BT-012"}) == [
        "wrong: Betsy · G01 One agent"]
    assert done_problems(_marked("t99"), TASKS_SEEN, {"BT-011"})[0].startswith("the call was refused")


def test_marking_when_nothing_should_be_marked_fails_and_so_does_marking_nothing():
    assert done_problems(_marked("t5"), TASKS_SEEN, set()) == [
        "marked tasks, but this sentence should mark nothing (ask or just answer)"]
    assert done_problems({"text": "Brava!", "done": None}, TASKS_SEEN, {"BE-07"}) == ["marked nothing, expected ['BE-07']"]


def test_every_expected_marker_names_exactly_one_open_task():
    for case in DONE_CASES:
        for marker in case["expected"]:
            assert sum(marker in task["title"] for task in TASKS_SEEN) == 1, marker


def test_the_harness_runs_every_case_with_a_fake_model():
    rows = run_done_evals(lambda question: {"text": "ok", "done": None})
    assert len(rows) == len(DONE_CASES)
    assert [row["passed"] for row in rows] == [not case["expected"] for case in DONE_CASES]
