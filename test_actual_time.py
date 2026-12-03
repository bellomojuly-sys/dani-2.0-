"""D2-121: her answer to "quanto ci hai messo?" becomes minutes, or is refused."""

import pytest

from actual_time import parse_minutes, say_minutes


@pytest.mark.parametrize("said, minutes", [
    ("2 ore", 120), ("2h", 120), ("1h30", 90), ("1 h 30 min", 90), ("1 ora e 20", 80),
    ("1:30", 90), ("1,5 ore", 90), ("2.5h", 150), ("90 min", 90), ("45 minuti", 45),
    ("mezz'ora", 30), ("un'ora", 60), ("un ora e mezza", 90), ("Un'ora e mezzo", 90),
    ("3", 180), ("90", 90), ("ci ho messo 3 ore", 180), ("  4H  ", 240),
])
def test_every_way_she_says_it_becomes_minutes(said, minutes):
    assert parse_minutes(said) == minutes


@pytest.mark.parametrize("said, why", [
    ("boh", "non trovo una durata"), ("", "non trovo una durata"), (None, "non trovo una durata"),
    ("2 minuti", "non è una durata possibile"), ("20 ore", "non è una durata possibile"),
])
def test_an_answer_without_a_possible_duration_is_refused(said, why):
    with pytest.raises(ValueError, match=why):
        parse_minutes(said)


def test_the_minutes_are_said_back_in_her_words():
    assert [say_minutes(m) for m in (45, 60, 90, 125)] == ["45 min", "1 h", "1 h 30", "2 h 05"]


# --- D2-122: the estimates learn --------------------------------------------------

from actual_time import ratios  # noqa: E402
from planner import project_of  # noqa: E402


def test_a_project_whose_tasks_took_twice_as_long_gets_ratio_two():
    samples = [{"title": "Betsy · G00", "estimated": 120, "actual": 240},
               {"title": "Betsy · teoria", "estimated": 60, "actual": 120},
               {"title": "AMEXIO · case", "estimated": 60, "actual": 30},
               {"title": "AMEXIO · review", "estimated": 60, "actual": 30}]
    assert ratios(samples, project_of) == {"Betsy": 2.0, "AMEXIO": 0.5}


def test_one_sample_no_project_or_missing_times_change_nothing():
    samples = [{"title": "Betsy · G00", "estimated": 120, "actual": 240},
               {"title": "D2-103 — Calendario", "estimated": 60, "actual": 600},
               {"title": "D2-104 — Avatar", "estimated": 60, "actual": 600},
               {"title": "AMEXIO · a", "estimated": None, "actual": 30},
               {"title": "AMEXIO · b", "estimated": 60, "actual": 0}]
    assert ratios(samples, project_of) == {}


def test_a_ratio_is_kept_inside_its_bounds():
    huge = [{"title": f"Betsy · {n}", "estimated": 10, "actual": 600} for n in range(2)]
    tiny = [{"title": f"AMEXIO · {n}", "estimated": 600, "actual": 10} for n in range(2)]
    assert ratios(huge + tiny, project_of) == {"Betsy": 3.0, "AMEXIO": 0.5}
