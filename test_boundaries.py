"""D2-130: the edges the tests did not touch.

Mutation testing (mutmut) changed each line on purpose (``<`` into ``<=``, a
``+=`` into ``=``, a limit by one) and these changes survived: no test saw the
difference. Each test below checks one edge exactly, so the change now fails.
"""

from datetime import date, datetime, timedelta, timezone

import pytest

from models import AMSTERDAM, Event, Step, Task


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=AMSTERDAM)


def event(title, start, end, calendar="studio", all_day=False):
    return Event(calendar=calendar, title=title, start=start, end=end, all_day=all_day)


# --- actual_time: the limits of a duration ----------------------------------------------

def test_a_duration_is_accepted_exactly_at_its_limits():
    from actual_time import parse_minutes
    assert parse_minutes("5 min") == 5 and parse_minutes("16 ore") == 16 * 60
    assert parse_minutes("12") == 12 * 60 and parse_minutes("13") == 13  # a bare 12 is hours, 13 minutes
    for text in ("4 min", "961 min"):
        with pytest.raises(ValueError, match="non è una durata possibile"):
            parse_minutes(text)


# --- how many at once: exactly the maximum passes ------------------------------------------

def test_exactly_the_maximum_number_of_tasks_or_events_is_accepted():
    from delete_events import MAX_DELETE, build_delete_proposal
    from done_tasks import MAX_DONE, build_done
    from postpone import MAX_POSTPONE, build_postpone

    tasks = {f"t{n}": Task(id=f"id{n}", title=f"Task {n}", status="Not Started") for n in range(1, 11)}
    assert len(build_done({"tasks": [f"t{n}" for n in range(1, MAX_DONE + 1)]}, tasks)) == MAX_DONE
    now = at(7, 9)
    proposal = build_postpone({"tasks": [f"t{n}" for n in range(1, MAX_POSTPONE + 1)], "from_day": "2026-12-08"},
                              tasks, [], now, "p")
    assert len(proposal.tasks) == MAX_POSTPONE
    events = {f"e{n}": Event(calendar="studio", title=f"E{n}", start=at(8, 10), end=at(8, 11), api_id=f"g{n}")
              for n in range(1, 11)}
    assert len(build_delete_proposal({"events": list(events)[:MAX_DELETE]}, events, ["studio"], "d").events) == MAX_DELETE


def test_a_failed_write_is_listed_after_what_was_marked():
    from done_tasks import DoneRecord, DoneTask, describe_done
    record = DoneRecord(id="r", tasks=[DoneTask(id="a", title="Betsy G00", status="In Progress")])
    assert describe_done(record, ["AMEXIO BE-07"]).splitlines() == [
        "Segnato come fatto in Notion:", "• Betsy G00", "", "Non sono riuscita a segnare:", "• AMEXIO BE-07"]


# --- postpone: the last day allowed and a block that ends now ------------------------------

def test_postpone_reaches_its_last_day_and_keeps_a_block_that_ends_now():
    from postpone import MAX_DAYS_AHEAD, build_postpone
    task = Task(id="g02", title="Betsy · G02", status="Not Started")
    now = at(7, 12)
    last = (now.date() + timedelta(days=MAX_DAYS_AHEAD)).isoformat()
    ended = event("Betsy · G02", at(7, 10), at(7, 12))  # ends exactly now: done or not, it stays
    proposal = build_postpone({"tasks": ["t1"], "from_day": last}, {"t1": task}, [ended], now, "p")
    assert proposal.from_day.isoformat() == last and proposal.remove == []
    assert "QUESTO" not in proposal.model_dump_json()


def test_one_removed_block_is_said_in_the_singular():
    from postpone import build_postpone, describe_postpone
    task = Task(id="g02", title="Betsy · G02", status="Not Started")
    later = event("Betsy · G02", at(7, 14), at(7, 16))
    text = describe_postpone(build_postpone({"tasks": ["t1"], "from_day": "2026-12-08"}, {"t1": task}, [later],
                                            at(7, 12), "p"))
    assert "Tolgo questo blocco già in calendario:" in text


# --- the cycle: an unconfirmed start ---------------------------------------------------------

def test_an_unconfirmed_start_counts_from_its_day_and_not_before():
    from cycle import CycleSettings, low_energy_day
    settings = CycleSettings(start=date(2026, 12, 10), confirmed=False, cycle_length=28, period_length=5)
    assert low_energy_day(date(2026, 12, 10), settings) is True  # the start day itself
    assert low_energy_day(date(2026, 12, 15), settings) is False  # after the period length: Dani stops assuming
    # Before the start, the estimate decides (two days before an expected start: "in arrivo").
    assert low_energy_day(date(2026, 12, 8), settings) is True
    assert low_energy_day(date(2026, 11, 25), settings) is False


# --- forecast: every free slot of the day counts ---------------------------------------------

def test_the_free_minutes_of_a_day_add_up_all_its_slots():
    from forecast import free_minutes
    lesson = event("Lezione", at(8, 11), at(8, 18), calendar="lezioni")
    assert free_minutes(date(2026, 12, 8), [lesson], at(8, 8)) == 60 + 120  # 10–11 and 18–20


# --- reminders: the exact edges of quiet time and of the hour ---------------------------------

def test_a_reminder_exactly_at_the_start_of_a_shift_is_silent_and_one_at_now_is_not_sent():
    from reminders import plan_day_messages
    shift = event("Turno", at(8, 17), at(8, 23), calendar="lavoro")
    call = event("Dentista", at(8, 17, 15), at(8, 17, 45), calendar="personale")  # reminder at 17:00 sharp
    assert [m["title"] for m in plan_day_messages(at(8, 9), [shift, call])
            if m["kind"] == "reminder"] == ["Tra 15 minuti: Turno"]
    dentist = event("Dentista", at(8, 10, 15), at(8, 11), calendar="personale")
    assert plan_day_messages(at(8, 10), [dentist])[:1] != [] and \
        all(m["kind"] != "reminder" for m in plan_day_messages(at(8, 10), [dentist]))  # 10:00 is now: too late


def test_a_reminder_at_the_end_of_a_shift_is_sent_and_the_evening_waits_for_a_late_shift():
    from reminders import plan_day_messages
    lesson = event("Lezione", at(8, 9), at(8, 11), calendar="università")
    after = event("Palestra", at(8, 11, 15), at(8, 12), calendar="personale")  # reminder at 11:00, when the lesson ends
    late = event("Turno", at(8, 17), at(8, 21), calendar="lavoro")  # ends exactly at 21:00
    messages = plan_day_messages(at(8, 8), [lesson, after, late])
    assert "Tra 15 minuti: Palestra" in [m["title"] for m in messages]
    assert [m["at"] for m in messages if m["kind"] == "evening"] == [at(8, 21)]


def test_four_messages_an_hour_and_one_an_hour_after_the_first_goes():
    from reminders import plan_day_messages

    def reminders_at(*starts):
        events = [event(f"E{n}", start, start + timedelta(minutes=5), calendar="personale")
                  for n, start in enumerate(starts)]
        return [m["at"] for m in plan_day_messages(at(8, 8), events) if m["kind"] == "reminder"]

    # Reminders at 10:45, 11:00, 11:15, 11:30 and 11:40: the fifth in the hour is dropped.
    assert reminders_at(at(8, 11), at(8, 11, 15), at(8, 11, 30), at(8, 11, 45), at(8, 11, 55)) == [
        at(8, 10, 45), at(8, 11), at(8, 11, 15), at(8, 11, 30)]
    # At 11:45 the one at 10:45 is exactly an hour old: it no longer counts.
    assert reminders_at(at(8, 11), at(8, 11, 15), at(8, 11, 30), at(8, 11, 45), at(8, 12))[-1] == at(8, 11, 45)


def test_the_evening_message_is_not_sent_once_its_minute_has_come():
    from reminders import plan_day_messages
    assert [m for m in plan_day_messages(at(8, 21), []) if m["kind"] == "evening"] == []


# --- week review: its first and last day ------------------------------------------------------

def test_the_review_looks_from_tomorrow_to_its_last_day():
    from week_review import HORIZON, review_week
    today = date(2026, 12, 7)  # Monday
    last = today + timedelta(days=HORIZON)
    old = event("Betsy · G00", datetime.combine(last, datetime.min.time(), AMSTERDAM).replace(hour=10),
                datetime.combine(last, datetime.min.time(), AMSTERDAM).replace(hour=12))
    review = review_week(today, [old], [])
    assert review["old"] == [old]  # a block on the last day is reviewed too
    assert review["empty_days"][0] == date(2026, 12, 8) and review["empty_days"][-1] == date(2026, 12, 14)  # day 7
    assert date(2026, 12, 13) not in review["empty_days"]  # Sunday


# --- plan message: lengths at their limit -----------------------------------------------------

def test_titles_and_lines_are_cut_only_past_their_limit():
    from plan_message import PART_CHARS, REASONING_CHARS, TITLE_CHARS, _one_line, plan_reasoning, short_title
    exact = "x" * TITLE_CHARS
    assert short_title(exact) == exact
    assert short_title("a" * (TITLE_CHARS - 2) + "  b c") == "a" * (TITLE_CHARS - 2) + "…"  # no space before …
    line = "parola " * 40
    assert _one_line("y" * PART_CHARS) == "y" * PART_CHARS
    cut = _one_line(line)
    assert cut.endswith("parola…") and len(cut) <= PART_CHARS and cut.count("parola") > 30
    reasoning = "z" * REASONING_CHARS
    assert plan_reasoning({"reasoning": reasoning}) == reasoning
    long = "w " * REASONING_CHARS
    assert plan_reasoning({"reasoning": long}).endswith("w…")


def test_old_blocks_over_two_months_name_both_months():
    from plan_message import OldBlock, describe_removal
    old = [OldBlock(key="a", title="Betsy · G00", start=at(30, 10).replace(month=11)),
           OldBlock(key="b", title="Betsy · G01", start=at(2, 10))]
    assert describe_removal(old) == "Tolgo 2 blocchi vecchi (30/11–2/12): G00, G01."
    same = [OldBlock(key="a", title="Betsy · G00", start=at(1, 10)), OldBlock(key="b", title="x", start=at(3, 10))]
    assert "(1–3/12)" in describe_removal(same)


def test_an_event_and_a_block_at_the_same_time_keep_their_order_and_all_day_events_end_the_day_before():
    from plan_message import describe_plan
    from propose import BlockProposal
    trip = event("Utrecht", at(8, 0), at(9, 0), all_day=True)  # all-day events end at the next midnight
    lesson = event("Zeta lezione", at(9, 10), at(9, 12), calendar="lezioni")
    block = BlockProposal(id="b", title="Alfa blocco", start=at(9, 10), end=at(9, 11))
    text = describe_plan([block], [trip, lesson], "ok")
    assert text.index("Zeta lezione") < text.index("Alfa blocco")  # by time only: the event first
    assert "Utrecht" not in text  # it is on the 8th, the plan is on the 9th


def test_a_plan_message_of_exactly_the_maximum_length_is_not_cut():
    from plan_message import MESSAGE_CHARS, describe_plan
    from propose import BlockProposal
    block = BlockProposal(id="b", title="A", start=at(9, 10), end=at(9, 11))
    body = describe_plan([block], [], "ok")
    reasoning = "r" * (MESSAGE_CHARS - len(body) - 2)
    assert len(describe_plan([block], [], "ok", reasoning)) == MESSAGE_CHARS
    assert "il resto del piano" not in describe_plan([block], [], "ok", reasoning)


def test_a_cut_plan_message_stays_inside_the_limit_and_keeps_whole_lines():
    from plan_message import CUT_DAYS, MESSAGE_CHARS, describe_plan
    from propose import BlockProposal
    blocks = [BlockProposal(id=str(n), title=f"Blocco numero {n} " + "x" * 20, start=at(1 + n % 26, 10),
                            end=at(1 + n % 26, 11), warnings=["w" * 60]) for n in range(80)]
    text = describe_plan(blocks, [], "ok", "r" * 3000)
    assert len(text) <= MESSAGE_CHARS and text.endswith(CUT_DAYS)
    room = MESSAGE_CHARS - len("r" * 3000 + "\n\nok") - len(CUT_DAYS) - 2
    days_part = text[len("r" * 3000 + "\n\nok"):-len(CUT_DAYS)].strip("\n")
    assert room - 120 < len(days_part) <= room  # as many lines as fit, never one more


# --- propose: zones, edges and the event being moved ------------------------------------------

def test_a_time_with_another_zone_is_turned_into_amsterdam_time():
    from propose import _amsterdam
    utc = datetime(2026, 12, 8, 9, 0, tzinfo=timezone.utc)
    assert _amsterdam(utc) == utc and _amsterdam(utc).hour == 10


def test_a_moved_event_does_not_clash_with_itself_and_touching_events_do_not_clash():
    from propose import build_proposal
    call = event("Call", at(8, 10), at(8, 11), calendar="personale")
    before = event("Prima", at(8, 9), at(8, 10, 30), calendar="lavoro")
    after = event("Dopo", at(8, 11, 30), at(8, 12), calendar="lavoro")
    touching = build_proposal({"event": "e1", "new_start": "2026-12-08T10:30", "new_end": "2026-12-08T11:30"},
                              {"e1": call, "e2": before, "e3": after}, ["personale"], "p")
    assert touching.warnings == []  # 10:30 is when «Prima» ends, 11:30 when «Dopo» starts
    overlap = build_proposal({"event": "e1", "new_start": "2026-12-08T10:15"}, {"e1": call, "e2": before},
                             ["personale"], "p")
    assert overlap.warnings == ["si sovrappone a «Prima» (09:00–10:30, lavoro)"]  # not to itself


def test_an_end_equal_to_the_start_is_refused():
    from propose import build_block_proposal, build_proposal
    call = event("Call", at(8, 10), at(8, 11), calendar="personale")
    with pytest.raises(ValueError, match="fine deve essere dopo"):
        build_proposal({"event": "e1", "new_start": "2026-12-08T12:00", "new_end": "2026-12-08T12:00"},
                       {"e1": call}, ["personale"], "p")
    task = Task(id="t", title="Task", status="Not Started")
    with pytest.raises(ValueError, match="fine deve essere dopo"):
        build_block_proposal({"task_id": "t", "start": "2026-12-08T12:00", "end": "2026-12-08T12:00"}, [task], [], "p")


def test_a_one_minute_task_and_a_deadline_of_today_are_fine():
    from propose import build_task_proposal
    proposal = build_task_proposal({"title": "Mail", "duration_minutes": 1, "deadline": "2026-12-08"}, set(), "p",
                                   today=date(2026, 12, 8))
    assert proposal.duration_minutes == 1 and proposal.warnings == []


def test_the_warnings_are_added_to_the_sentence_not_in_its_place():
    from propose import BlockProposal, Proposal, TaskProposal, describe, describe_block, describe_task
    move = Proposal(id="p", event_key="k", title="Call", calendar="personale", old_start=at(8, 10), old_end=at(8, 11),
                    new_start=at(8, 12), new_end=at(8, 13), warnings=["è di domenica"])
    block = BlockProposal(id="b", title="Studio", start=at(8, 10), end=at(8, 11), warnings=["è di domenica"])
    task = TaskProposal(id="t", title="Mail", warnings=["la scadenza è già passata"])
    for text in (describe(move), describe_block(block), describe_task(task)):
        assert not text.startswith(" Attenzione") and "Attenzione:" in text


def test_a_block_ending_exactly_at_the_last_hour_is_fine_and_one_minute_later_is_flagged():
    from propose import day_rule_warnings
    assert day_rule_warnings(at(8, 18), at(8, 20), []) == []
    assert day_rule_warnings(at(8, 18), at(8, 20, 1), []) == ["finisce dopo le 20:00"]


def test_a_block_starting_before_ten_is_moved_only_with_thirty_minutes_left():
    from propose import _from_day_start
    assert _from_day_start(at(8, 9, 15), at(8, 10, 30)) == at(8, 10)  # exactly 30 minutes after 10:00
    assert _from_day_start(at(8, 9, 15), at(8, 10, 29)) == at(8, 9, 15)
    assert _from_day_start(at(8, 10), at(8, 12)) == at(8, 10)


def test_plan_limits_touching_blocks_and_a_full_day():
    from propose import MAX_PLAN_BLOCKS, build_plan_proposals
    ids = iter(range(1000))
    new_id = lambda: f"b{next(ids)}"
    with pytest.raises(ValueError, match="non contiene blocchi"):
        build_plan_proposals(["not", "a", "dict"], [], new_id)
    many = [{"title": f"B{n}", "start": f"2026-12-{8 + n // 4:02d}T{10 + 2 * (n % 4):02d}:00",
             "end": f"2026-12-{8 + n // 4:02d}T{11 + 2 * (n % 4):02d}:00"} for n in range(MAX_PLAN_BLOCKS)]
    assert len(build_plan_proposals({"blocks": many}, [], new_id)) == MAX_PLAN_BLOCKS
    touching = [{"title": "A", "start": "2026-12-08T10:00", "end": "2026-12-08T11:00"},
                {"title": "B", "start": "2026-12-08T11:00", "end": "2026-12-08T12:00"}]
    assert [p.warnings for p in build_plan_proposals({"blocks": touching}, [], new_id)] == [[], []]
    full = [{"title": "A", "start": "2026-12-08T10:00", "end": "2026-12-08T13:30"},
            {"title": "B", "start": "2026-12-08T14:00", "end": "2026-12-08T17:30"}]  # exactly 7 hours
    assert [p.warnings for p in build_plan_proposals({"blocks": full}, [], new_id)] == [[], []]
    over = full + [{"title": "C", "start": "2026-12-08T18:00", "end": "2026-12-08T18:30"}]
    assert all("supera le 7 ore" in p.warnings[-1] for p in build_plan_proposals({"blocks": over}, [], new_id))
    assert build_plan_proposals({"blocks": touching}, [], new_id)[0].task_id is None


# --- planner: titles at their limit, a deadline of today, the earliest slot ---------------------

def test_a_step_title_is_cut_only_past_its_limit():
    from planner import STEP_TITLE_CHARS, _block_title
    task = Task(id="t", title="Betsy · G02", status="Not Started")
    exact = "s" * STEP_TITLE_CHARS
    assert _block_title([task, 60, exact]) == f"Betsy · G02 — {exact}"
    long = "a" * (STEP_TITLE_CHARS - 2) + "  " + "b" * 10
    assert _block_title([task, 60, "  " + long]) == "Betsy · G02 — " + ("  " + long)[:STEP_TITLE_CHARS - 1].rstrip() + "…"


def test_a_task_due_today_is_still_the_one_for_today():
    from planner import _task_for
    due = Task(id="a", title="Betsy · G01", status="Not Started", deadline=date(2026, 12, 8))
    later = Task(id="b", title="Betsy · G02", status="Not Started", deadline=date(2026, 12, 20))
    assert _task_for([[due, 60, None], [later, 60, None]], date(2026, 12, 8))[0] is due


def test_a_task_not_startable_yet_stops_the_ones_after_it_but_an_earlier_one_still_comes():
    from planner import _task_for
    late = Task(id="a", title="Betsy · G00", status="Not Started", deadline=date(2026, 12, 1))
    waiting = Task(id="b", title="Betsy · G01", status="Not Started", earliest_start=date(2026, 12, 10))
    after = Task(id="c", title="Betsy · G02", status="Not Started")
    assert _task_for([[late, 60, None], [waiting, 60, None], [after, 60, None]], date(2026, 12, 8))[0] is late


def test_the_earliest_slot_of_any_list_wins_and_a_short_one_is_skipped():
    from planner import _take_earliest
    free = [(at(8, 10), at(8, 10, 20)), (at(8, 14), at(8, 16))]  # 20 minutes: too short
    lesson = [(at(8, 12), at(8, 13))]
    assert _take_earliest([free, lesson], 60, 60) == (at(8, 12), at(8, 13))
    same = [(at(8, 12), at(8, 14))]
    first = [(at(8, 12), at(8, 13))]
    assert _take_earliest([first, same], 60, 60) == (at(8, 12), at(8, 13)) and same == [(at(8, 12), at(8, 14))]


# --- live: what the model is given ----------------------------------------------------------------

def test_the_priority_is_asked_with_today_and_the_split_with_the_mondays_and_facts():
    from live import Live
    asked = {}
    now = at(9, 13)  # Wednesday

    def prioritize(tasks, today, context):
        asked["today"] = today
        return {"ok": False, "reason": "x", "priority": None}

    def choose(context, facts):
        asked["facts"] = facts
        return {"weeks": [{"monday": "2026-12-07", "Competenze": 7, "AMEXIO": 8, "Betsy": 5, "reason": "r"}]}

    live = Live(lambda: [], lambda s, e: [], prioritize, clock=lambda: now, choose_split=choose)
    live.refresh("all")
    live.update_priority("ctx")
    live.update_split("ctx")
    assert asked["today"] == date(2026, 12, 9)
    assert asked["facts"][0].startswith("Week of 2026-12-07:")  # the week of today's Monday comes first
    assert date(2026, 12, 7) in live.week_split  # a Monday, the week it was asked for


# --- forecast: past deadlines, the exact ratios and the lines after a past one ----------------

def test_every_past_deadline_gets_its_row_and_the_guesses_add_up():
    from forecast import forecast
    tasks = [Task(id="a", title="A", status="Not Started", deadline=date(2026, 12, 1)),
             Task(id="b", title="B", status="Not Started", deadline=date(2026, 12, 2)),
             Task(id="c", title="C", status="Not Started", deadline=date(2026, 12, 3), duration_minutes=30)]
    rows = forecast(tasks, [], at(7, 9), real=[date(2026, 12, 1)])
    assert [(r["status"], r["guessed"], r["free_minutes"], r["missing_minutes"]) for r in rows] == [
        ("scaduta", 1, 0, 60), ("oltre", 2, 0, 120), ("oltre", 2, 0, 150)]


@pytest.mark.parametrize("minutes, status", [(42, "in linea"), (60, "stretta"), (61, "oltre")])
def test_the_ratio_limits_are_inclusive(minutes, status):
    from forecast import forecast
    task = Task(id="a", title="A", status="Not Started", deadline=date(2026, 12, 7), duration_minutes=minutes)
    row = forecast([task], [], at(7, 19))[0]  # one free hour left today, 19–20
    assert (row["free_minutes"], row["status"], row["missing_minutes"]) == (60, status, max(0, minutes - 60))


def test_no_free_time_left_is_at_risk_with_all_the_work_missing():
    from forecast import forecast
    task = Task(id="a", title="A", status="Not Started", deadline=date(2026, 12, 7), duration_minutes=30)
    row = forecast([task], [], at(7, 20), real=[date(2026, 12, 7)])[0]
    assert (row["status"], row["missing_minutes"]) == ("a rischio", 30)


def test_the_lines_after_a_past_deadline_are_still_written_and_long_lists_are_cut_to_two():
    from forecast import describe
    past = {"deadline": "2026-12-01", "titles": ["A", "B", "C"], "status": "scaduta", "past": True}
    soft = {"deadline": "2026-12-02", "titles": ["D", "F"], "status": "oltre", "past": True}
    ahead = {"deadline": "2026-12-09", "titles": ["E"], "status": "in linea", "past": False, "real": False,
             "work_minutes": 60, "free_minutes": 600, "missing_minutes": 0, "guessed": 0}
    assert describe([past, soft, ahead]) == [
        "Scaduto il 2026-12-01: A, B e altri 1.", "Passata la data provvisoria del 2026-12-02: D, F.",
        "Entro il 2026-12-09, provvisoria (E): 1 h di lavoro, 10 h libere → in linea."]


# --- the last edges: schemas, prompts, mail login, split, ratios, competences ---------------

def test_read_schemas_are_strict_and_name_their_tool_and_fields():
    from reader import read_found_schema, read_page_schema
    page = read_page_schema({"Piano": "p1"})["function"]
    assert page["name"] == "read_page" and page["parameters"]["required"] == ["name"]
    assert page["parameters"]["additionalProperties"] is False
    assert page["description"].startswith("Read the text of one of Giulia's Notion pages")
    found = read_found_schema({"Piano": "p1"})["function"]
    assert found["name"] == "read_page" and set(found["parameters"]["properties"]) == {"name", "id"}
    assert found["description"].startswith("Read one of Giulia's Notion pages")


def test_the_prompt_shows_timed_events_with_their_hours_and_the_done_rule_only_with_mark_done():
    from chat import DONE_RULE, build_chat_messages, chat_turn, describe_state
    state = {"now": "2026-12-07T09:00:00+01:00", "days": ["2026-12-07"], "blocks": [], "tasks": [],
             "events": [{"calendar": "c", "title": "Call", "start": "2026-12-07T10:00:00+01:00",
                         "end": "2026-12-07T11:00:00+01:00", "all_day": False}]}
    assert "- e1: 2026-12-07 10:00-11:00 [c] Call" in describe_state(state)
    assert DONE_RULE not in build_chat_messages("", state, [], "ciao")[0]["content"]
    sent = []
    from types import SimpleNamespace
    message = SimpleNamespace(content="Ok.", tool_calls=None)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **kw: sent.append(kw) or SimpleNamespace(choices=[SimpleNamespace(message=message)]))))
    chat_turn(client, "", state, [], "ciao", done_schema={"d": 1})
    assert DONE_RULE in sent[0]["messages"][0]["content"]


def test_gmail_logs_in_on_its_host_with_her_address_and_app_password():
    from mail_client import read_recent
    seen = []

    class Box:
        def __init__(self, host, timeout=None):
            seen.append(("host", host))

        def login(self, user, password):
            seen.append(("login", user, password))

        def select(self, box, readonly=False):
            return "OK", [b"0"]

        def search(self, charset, criteria):
            return "OK", [b""]

        def logout(self):
            pass

    read_recent("me@gmail.com", "app-pass", datetime(2026, 12, 7, tzinfo=timezone.utc), host="imap.x", imap=Box)
    assert seen == [("host", "imap.x"), ("login", "me@gmail.com", "app-pass")]


def test_week_facts_take_a_deadline_on_monday_but_not_on_the_next_one():
    from split import week_facts
    monday = date(2026, 12, 7)
    tasks = [Task(id="a", title="AMEXIO review", status="Not Started", deadline=monday),
             Task(id="b", title="Betsy G03", status="Not Started", deadline=monday + timedelta(days=7))]
    line = week_facts([monday], tasks, [])[0]
    assert "AMEXIO review" in line and "Betsy G03" not in line


def test_a_week_at_the_hour_limits_is_accepted_and_a_bad_week_does_not_stop_the_next():
    from split import MAX_PROJECT_HOURS, build_split, check_week
    full = {"monday": "2026-12-07", "Competenze": 7, "AMEXIO": MAX_PROJECT_HOURS, "Betsy": 0, "reason": "r"}
    budgets, _ = check_week(full, 7 + MAX_PROJECT_HOURS)  # exactly the free hours
    assert dict(budgets)["AMEXIO"] == MAX_PROJECT_HOURS
    mondays = {date(2026, 12, 7), date(2026, 12, 14)}
    bad = {**full, "Competenze": 1}
    good = {**full, "monday": "2026-12-14"}
    chosen, problems = build_split({"weeks": [bad, good]}, mondays, {m: 40 for m in mondays})
    assert list(chosen) == [date(2026, 12, 14)] and problems[0].startswith("2026-12-07")


def test_a_sample_of_no_project_does_not_stop_the_others_and_ratios_have_two_decimals():
    from actual_time import MIN_SAMPLES, ratios
    from planner import project_of
    samples = [{"title": "Spesa", "estimated": 10, "actual": 20}] + \
        [{"title": "AMEXIO x", "estimated": 300, "actual": 400}] * MIN_SAMPLES
    assert ratios(samples, project_of) == {"AMEXIO": 1.33}


def test_an_area_with_every_task_done_has_no_next_task(tmp_path):
    import competences
    from test_competences import area, write
    loaded = competences.load(write(tmp_path, [area(tasks=[{"title": "measure", "done": True}])]))
    assert competences.focus(loaded)["next_task"] is None


def test_a_long_line_is_cut_at_its_last_whole_word():
    from plan_message import PART_CHARS, _one_line
    words = ("abcd " * PART_CHARS).strip()
    cut = _one_line(words)
    assert cut == ("abcd " * ((PART_CHARS - 1) // 5)).strip() + "…"


def test_a_cut_plan_message_is_never_over_the_limit_whatever_the_reasoning_length():
    # D2-130 bug: the cut counted two line breaks instead of three, so a message could be 3801 characters.
    from plan_message import MESSAGE_CHARS, describe_plan
    from propose import BlockProposal
    blocks = [BlockProposal(id=str(n), title=f"B{n}", start=at(1 + n % 26, 10), end=at(1 + n % 26, 11))
              for n in range(80)]
    lengths = [len(describe_plan(blocks, [], "ok", "r" * size)) for size in range(2000, 3500)]
    assert max(lengths) == MESSAGE_CHARS  # the limit is reached, never passed
