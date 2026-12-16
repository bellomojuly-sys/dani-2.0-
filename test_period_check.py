"""D2-146: when Dani asks "ti è arrivato il ciclo?" and what she says."""

from datetime import date

from cycle import CycleSettings
from cycle_history import lengths_from
from period_check import period_due, period_question

say = lambda day: day.isoformat()


def test_nothing_without_a_cycle_or_before_the_expected_day():
    assert period_due(date(2026, 12, 1), None) is None
    assert period_due(date(2026, 12, 1), CycleSettings(start=date(2026, 12, 2))) is None


def test_an_expected_start_not_confirmed_is_due_from_its_day():
    due = period_due(date(2026, 12, 4), CycleSettings(start=date(2026, 12, 2)))
    assert due == {"expected": date(2026, 12, 2), "late_days": 2}


def test_a_confirmed_start_expects_the_next_one_a_cycle_later():
    cycle = CycleSettings(start=date(2026, 11, 3), cycle_length=29, confirmed=True)
    assert period_due(date(2026, 12, 1), cycle) is None
    assert period_due(date(2026, 12, 2), cycle) == {"expected": date(2026, 12, 2), "late_days": 0}


def test_the_question_says_the_days_late():
    assert period_question({"expected": date(2026, 12, 2), "late_days": 0}, say).startswith("Oggi ti dovrebbe arrivare")
    assert "1 giorno di ritardo" in period_question({"expected": date(2026, 12, 2), "late_days": 1}, say)
    assert "3 giorni di ritardo" in period_question({"expected": date(2026, 12, 2), "late_days": 3}, say)


def test_the_averages_become_lengths_rounded_half_up_and_impossible_ones_are_left_out():
    assert lengths_from({"length": 28.5, "period_days": 4.4}) == {"cycle_length": 29, "period_length": 4}
    assert lengths_from({"length": None, "period_days": 5}) == {"period_length": 5}
    assert lengths_from({"length": 60, "period_days": 1}) == {}
