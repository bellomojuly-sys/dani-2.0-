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
