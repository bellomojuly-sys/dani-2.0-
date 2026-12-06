"""D2-130: the edges of the small modules that mutation testing found unchecked.

Mood, week focus, token usage, the wake-up, the wake-up call, the briefing and
the competences: each test fails if one line is changed.
"""

from datetime import date, datetime, timedelta
from types import SimpleNamespace

from models import AMSTERDAM

TODAY = date(2026, 12, 7)  # a Monday


def saver(rows):
    """A fake Notion: a new page id on create, the same id on update."""
    def save(key, value, page_id):
        page_id = page_id or f"page{len(rows) + 1}"
        rows.append(page_id)
        return page_id
    return save


# --- mood --------------------------------------------------------------------------------

def test_a_second_mood_of_the_day_updates_its_page_and_yesterday_is_the_day_before():
    from mood import MoodLog
    pages = []
    loaded = []
    log = MoodLog(lambda since: loaded.append(since) or {}, saver(pages))
    log.refresh(TODAY)
    log.set(TODAY - timedelta(days=1), {"energy": 3})
    log.set(TODAY, {"energy": 4})
    log.set(TODAY, {"energy": 2})
    assert loaded == [TODAY] and pages == ["page1", "page2", "page2"]
    status = log.status(TODAY)
    assert status["yesterday"] == {"energy": 3, "sleep": None, "note": ""} and status["mood"]["energy"] == 2


def test_the_mood_line_names_sleep_and_note_and_six_hours_is_not_a_short_night():
    from mood import mood_prompt
    text = mood_prompt({"mood": {"energy": 4, "sleep": 6, "note": "ok"}})
    assert text == 'Today she said: energy 4/5, slept 6 hours, "ok".'


# --- week focus ----------------------------------------------------------------------------

def test_a_second_focus_of_the_week_updates_its_page_and_the_longest_focus_is_accepted():
    from focus import MAX_FOCUS, WeekFocus
    pages, loaded = [], []
    focus = WeekFocus(lambda since: loaded.append(since) or {}, saver(pages))
    focus.refresh(TODAY)
    focus.set(TODAY + timedelta(days=7), "Betsy")
    focus.set(TODAY, "AMEXIO")
    focus.set(TODAY, "x" * MAX_FOCUS)
    assert loaded == [TODAY] and pages == ["page1", "page2", "page2"]


# --- token usage ---------------------------------------------------------------------------

def test_a_failed_save_does_not_stop_the_next_rows_and_every_save_is_counted():
    from usage import UsageLog
    log = UsageLog(lambda: TODAY)
    for kind in ("a", "b", "c"):
        log.record("m", kind, None)

    def save(row, page_id):
        if row.kind == "a":
            raise RuntimeError("Notion down")
        return f"p-{row.kind}"

    assert log.flush(save) == 2 and log.page_ids[(TODAY, "m", "c")] == "p-c"


def test_the_month_starts_exactly_thirty_days_back_and_a_missing_model_is_a_question_mark():
    from usage import MeteredClient, UsageLog
    days = iter([TODAY - timedelta(days=29), TODAY - timedelta(days=30), TODAY])
    log = UsageLog(lambda: next(days))
    log.record("m", "chat", SimpleNamespace(prompt_tokens=5, completion_tokens=1))
    log.record("m", "chat", SimpleNamespace(prompt_tokens=7, completion_tokens=1))
    assert log.summary()["month"]["input"] == 5
    answer = SimpleNamespace(usage=None)
    other = UsageLog(lambda: TODAY)
    client = MeteredClient(SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(
        create=lambda **arguments: answer))), other, "chat")
    client.chat.completions.create(messages=[])
    assert list(other.rows) == [(TODAY, "?", "chat")]


# --- the wake-up ---------------------------------------------------------------------------

def test_the_first_commitment_is_the_earliest_one_still_ahead_today():
    from models import Event
    from wake import first_commitment
    now = datetime(2026, 12, 7, 7, 0, tzinfo=AMSTERDAM)

    def at(hour, day=7, all_day=False):
        start = datetime(2026, 12, day, hour, 0, tzinfo=AMSTERDAM)
        return Event(calendar="c", title=f"{day}-{hour}", start=start, end=start + timedelta(hours=1), all_day=all_day)

    events = [at(11), at(9), at(6), at(8, day=8), at(0, all_day=True), at(7)]
    assert first_commitment(events, now).title == "7-9"


def test_only_the_last_follow_up_rings_through_and_brava_is_normal_priority():
    from wake import FOLLOW_UPS, snooze_messages, stopped_message
    now = datetime(2026, 12, 7, 7, 0, tzinfo=AMSTERDAM)
    assert [m["priority"] for m in snooze_messages(1, now, [])] == [5] + [4] * (len(FOLLOW_UPS) - 1) + [5]
    assert stopped_message(1)["priority"] == 3


# --- the wake-up call ----------------------------------------------------------------------

def test_the_call_window_is_one_hour_and_the_next_call_is_three_minutes_later():
    from wake_call import RETRY_MINUTES, Morning
    wake_at = datetime(2026, 12, 7, 7, 0, tzinfo=AMSTERDAM)
    morning = Morning(TODAY)
    assert morning.due(wake_at + timedelta(minutes=59), wake_at)
    assert not morning.due(wake_at + timedelta(hours=1), wake_at)
    morning.calling(wake_at)
    assert morning.next_call == wake_at + timedelta(minutes=RETRY_MINUTES)


def test_an_answer_said_aloud_wakes_her():
    from wake_call import Morning
    morning = Morning(TODAY)
    morning.calling(datetime(2026, 12, 7, 7, 0, tzinfo=AMSTERDAM))
    assert morning.answer("", f"fa {morning.question['answer']}") == ("awake", None)


def test_a_question_uses_its_whole_range():
    from wake_call import new_question
    asked = []
    rng = SimpleNamespace(randint=lambda low, high: asked.append((low, high)) or low)
    assert new_question(rng) == {"text": "Quanto fa 12 per 3?", "answer": 36}
    assert asked == [(12, 49), (3, 9)]


# --- the briefing --------------------------------------------------------------------------

def _row(start, end, title, day="2026-12-07"):
    return {"title": title, "start": f"{day}T{start}:00+01:00", "end": f"{day}T{end}:00+01:00", "all_day": False}


def test_touching_events_do_not_clash_and_a_lesson_pair_does_not_hide_a_real_clash():
    from briefing import build_briefing
    events = [_row("09:00", "12:00", "Lezione"), _row("09:30", "10:30", "Studio a lezione"),
              _row("11:00", "12:30", "Call"), _row("12:30", "13:00", "Pranzo")]
    text = build_briefing({"today": "2026-12-07", "events": events, "tasks": []})["text"]
    assert text.endswith("⚠ «Call» delle 11:00 è sopra «Lezione».")
    assert "Pranzo» delle" not in text


def test_a_deadline_today_or_in_exactly_a_week_is_named_and_sunday_has_no_task_line():
    from briefing import TITLE_CHARS, _short, build_briefing
    block = [_row("10:00", "12:00", "AMEXIO · AMX-09")]

    def line(deadline, day="2026-12-07", events=block):
        state = {"today": day, "events": events, "tasks": [{"title": "AMX-09 Case model", "deadline": deadline}]}
        return build_briefing(state)["text"]

    assert "(scade il 7/12)" in line("2026-12-07") and "(scade il 14/12)" in line("2026-12-14")
    assert "scade" not in line("2026-12-15")
    sunday = line("2026-12-20", "2026-12-13", [_row("10:00", "12:00", "AMEXIO · AMX-09", "2026-12-13")])
    assert "domenica" in sunday and "La cosa che conta" not in sunday
    exact = "t" * TITLE_CHARS
    assert _short(exact) == exact and _short(exact + "  x") == "t" * (TITLE_CHARS - 1) + "…"
    assert _short("a" * (TITLE_CHARS - 2) + " b c") == "a" * (TITLE_CHARS - 2) + "…"


# --- competences ---------------------------------------------------------------------------

def test_the_summary_counts_only_the_measured_areas(tmp_path):
    import competences
    from test_competences import area, write
    loaded = competences.load(write(tmp_path, [
        area(current=40, measured_on="2026-12-01"), area(id="sql", name="SQL", priority=2),
        area(id="rag", name="RAG", priority=3, current=10, measured_on="2026-12-02")]))
    result = competences.summary(loaded)
    assert (result["measured"], result["total"]) == (2, 3) and result["areas"][0]["measured_on"] == "2026-12-01"
