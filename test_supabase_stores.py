"""D2-151: Dani's own data in Supabase kv (diary, focus, token usage, her two pages)."""

from datetime import date

import pytest

import supabase_stores as own
from focus import WeekFocus
from mood import Mood, MoodLog
from usage import UsageLog, UsageRow


class FakeKV:
    """Supabase kv as the real one: text values, prefix reads, failures on demand."""

    def __init__(self):
        self.kv, self.down = {}, False

    def get(self, key):
        if self.down:
            raise RuntimeError("memory could not be reached")
        return self.kv.get(key)

    def put(self, key, value):
        if self.down:
            raise RuntimeError("memory answered HTTP 500")
        assert isinstance(value, str)  # kv.value is text
        self.kv[key] = value

    def get_prefix(self, prefix):
        if self.down:
            raise RuntimeError("memory could not be reached")
        return {k: v for k, v in sorted(self.kv.items()) if k.startswith(prefix)}


DAY = date(2026, 12, 16)


def test_the_mood_diary_is_saved_in_supabase_and_read_back_after_a_restart():
    memory = FakeKV()
    MoodLog(*own.mood_store(memory)).set(DAY, {"energy": 2, "sleep": 5.5, "note": "stanca"})
    assert "mood:2026-12-16" in memory.kv
    restarted = MoodLog(*own.mood_store(memory))
    restarted.refresh(date(2026, 12, 1))
    assert restarted.get(DAY) == Mood(energy=2, sleep=5.5, note="stanca")


def test_a_second_mood_the_same_day_replaces_the_first():
    memory = FakeKV()
    log = MoodLog(*own.mood_store(memory))
    log.set(DAY, {"energy": 2})
    log.set(DAY, {"energy": 4})
    assert len(memory.kv) == 1 and Mood.model_validate_json(memory.kv["mood:2026-12-16"]).energy == 4


def test_mood_days_before_since_and_broken_entries_are_skipped():
    memory = FakeKV()
    memory.kv["mood:2026-11-01"] = Mood(energy=3).model_dump_json()
    memory.kv["mood:2026-12-15"] = "not json"
    memory.kv["mood:2026-12-16"] = Mood(energy=5).model_dump_json()
    load, _ = own.mood_store(memory)
    assert list(load(date(2026, 12, 1))) == [DAY]


def test_the_week_focus_is_saved_in_supabase_and_read_back():
    memory = FakeKV()
    WeekFocus(*own.focus_store(memory)).set(date(2026, 12, 14), "Betsy e Python")
    restarted = WeekFocus(*own.focus_store(memory))
    restarted.refresh(date(2026, 12, 7))
    assert restarted.get(date(2026, 12, 14)) == "Betsy e Python"


def test_the_token_usage_is_saved_in_supabase_and_reloaded():
    memory = FakeKV()
    log = UsageLog(lambda: DAY)

    class Usage:
        prompt_tokens, completion_tokens = 100, 20

    log.record("deepseek-chat", "chat", Usage())
    load, save = own.usage_store(memory)
    assert log.flush(save) == 1
    restarted = UsageLog(lambda: DAY)
    restarted.load(load(date(2026, 11, 16)))
    assert restarted.summary()["today"] == {"input": 100, "output": 20, "calls": 1}


def test_a_failed_usage_save_keeps_the_count_for_the_next_flush():
    memory = FakeKV()
    log = UsageLog(lambda: DAY)
    log.record("m", "chat", None)
    _, save = own.usage_store(memory)
    memory.down = True
    assert log.flush(save) == 0
    memory.down = False
    assert log.flush(save) == 1 and "usage:2026-12-16|m|chat" in memory.kv


def test_her_pages_are_written_and_read_back():
    memory = FakeKV()
    assert own.read_page(memory, "life") == ""
    own.write_page(memory, "life", "  Lavoro al ristorante.  ")
    assert own.read_page(memory, "life") == "Lavoro al ristorante."


@pytest.mark.parametrize("name, text", [("other", "x"), ("life", "x" * (own.MAX_PAGE + 1))])
def test_an_unknown_page_or_a_text_too_long_is_refused(name, text):
    with pytest.raises(ValueError):
        own.write_page(FakeKV(), name, text)


def test_import_once_copies_notion_and_never_overwrites_supabase():
    memory = FakeKV()
    memory.kv["focus:2026-12-14"] = "saved in the app"
    copied = own.import_once(memory, "focus", lambda: {"focus:2026-12-14": "old notion", "focus:2026-12-07": "older"})
    assert copied == 1
    assert memory.kv["focus:2026-12-14"] == "saved in the app" and memory.kv["focus:2026-12-07"] == "older"
    # Done once: a second start does not read Notion again.
    assert own.import_once(memory, "focus", lambda: pytest.fail("Notion read twice")) is None


def test_a_failed_notion_read_is_tried_again_at_the_next_start():
    memory = FakeKV()

    def broken():
        raise RuntimeError("Notion down")

    assert own.import_once(memory, "mood", broken) is None
    assert "imported:mood" not in memory.kv
    assert own.import_once(memory, "mood", lambda: {"mood:2026-12-16": Mood(energy=3).model_dump_json()}) == 1


def test_notion_rows_become_kv_entries():
    mood = Mood(energy=4)
    assert own.notion_mood_entries({DAY: (mood, "page")}) == {"mood:2026-12-16": mood.model_dump_json()}
    assert own.notion_focus_entries({date(2026, 12, 14): ("x", "p")}) == {"focus:2026-12-14": "x"}
    row = UsageRow(day=DAY, model="m", kind="chat", calls=1)
    assert own.notion_usage_entries([(row, "p")]) == {"usage:2026-12-16|m|chat": row.model_dump_json()}
    assert own.notion_page_entries("life", " testo ") == {"page:life": "testo"}
