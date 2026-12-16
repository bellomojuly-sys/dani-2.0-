"""D2-147: the history of her cycles, with fixed dates and a fake memory store."""

import json
from datetime import date

import pytest

from cycle import CycleSettings
from cycle_history import CycleEntry, CycleHistory, describe, expected_start


class FakeKv:
    """Supabase kv keeps text, like the real table."""

    def __init__(self):
        self.kv = {}

    def get(self, key):
        return self.kv.get(key)

    def put(self, key, value):
        assert isinstance(value, str)
        self.kv[key] = value


def test_a_confirmed_start_is_kept_with_its_expected_date_and_read_back():
    memory = FakeKv()
    CycleHistory(memory).started(date(2026, 12, 3), expected=date(2026, 12, 1))
    again = CycleHistory(memory)  # a restart: a new object, the same store
    cycle = describe(again.entries())["cycles"][0]
    assert (cycle["start"], cycle["expected"], cycle["late_days"]) == ("2026-12-03", "2026-12-01", 2)
    assert json.loads(memory.kv["cycle_history"])[0]["start"] == "2026-12-03"


def test_two_confirmations_the_same_day_add_one():
    history = CycleHistory()
    history.started(date(2026, 12, 3), expected=date(2026, 12, 1))
    history.started(date(2026, 12, 3))
    assert len(history.entries()) == 1 and history.entries()[0].expected == date(2026, 12, 1)


def test_lengths_and_averages_on_a_fixed_history():
    entries = [CycleEntry(start=date(2026, 9, 1), end=date(2026, 9, 5)),
               CycleEntry(start=date(2026, 10, 1), expected=date(2026, 9, 29), end=date(2026, 10, 4)),
               CycleEntry(start=date(2026, 10, 29), expected=date(2026, 10, 29))]
    table = describe(entries)
    assert [c["length"] for c in table["cycles"]] == [30, 28, None]  # the last one is still running
    assert [c["period_days"] for c in table["cycles"]] == [5, 4, None]
    assert [c["late_days"] for c in table["cycles"]] == [None, 2, 0]
    assert table["averages"] == {"length": 29, "period_days": 4.5, "late_days": 1, "count": 3, "finished": 2}


def test_an_empty_history_has_no_invented_averages():
    assert describe([]) == {"cycles": [], "averages": {"length": None, "period_days": None, "late_days": None, "count": 0, "finished": 0}}


def test_a_past_cycle_typed_by_hand_and_its_end():
    history = CycleHistory()
    history.add("2026-11-02", "2026-11-06")
    history.add("2026-11-30")
    history.ended(date(2026, 11, 30), date(2026, 12, 4))
    assert [(e.start.isoformat(), e.end.isoformat()) for e in history.entries()] == [
        ("2026-11-02", "2026-11-06"), ("2026-11-30", "2026-12-04")]


@pytest.mark.parametrize("start, end", [("2026-11-10", "2026-11-09"), ("2026-11-01", "2026-11-20"), ("ieri", None)])
def test_wrong_dates_are_refused_and_nothing_is_saved(start, end):
    history = CycleHistory()
    with pytest.raises(ValueError):
        history.add(start, end)
    assert history.entries() == []


def test_an_end_for_an_unknown_cycle_or_a_wrong_end_is_refused():
    history = CycleHistory()
    history.add("2026-11-02")
    with pytest.raises(KeyError):
        history.ended(date(2026, 10, 1), date(2026, 10, 4))
    with pytest.raises(ValueError):
        history.ended(date(2026, 11, 2), date(2026, 11, 1))
    assert history.entries()[0].end is None


def test_a_mistake_can_be_removed():
    history = CycleHistory()
    history.add("2026-11-02")
    history.remove(date(2026, 11, 2))
    assert history.entries() == []
    with pytest.raises(KeyError):
        history.remove(date(2026, 11, 2))


def test_the_expected_start_comes_from_the_settings_before():
    assert expected_start(None, date(2026, 12, 3)) is None
    waiting = CycleSettings(start=date(2026, 12, 1), cycle_length=28, confirmed=False)
    assert expected_start(waiting, date(2026, 12, 3)) == date(2026, 12, 1)  # she had set it as expected
    running = CycleSettings(start=date(2026, 11, 3), cycle_length=28, confirmed=True)
    assert expected_start(running, date(2026, 12, 3)) == date(2026, 12, 1)  # one length on
    assert expected_start(running, date(2026, 11, 3)) is None
