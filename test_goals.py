"""The goal of the month from her 2027 plan. No clock: today is passed in."""

from datetime import date

from goals import month_goal


def test_each_month_of_2027_shows_its_own_goal():
    assert month_goal(date(2027, 3, 10))["goal"] == "2 clienti fissi"
    assert month_goal(date(2027, 3, 10))["month"] == "marzo 2027"
    assert month_goal(date(2027, 12, 31))["goal"] == "8 clienti fissi"
    assert month_goal(date(2027, 3, 10))["upcoming"] is False


def test_before_the_plan_starts_january_is_shown_as_the_next_goal():
    goal = month_goal(date(2026, 12, 15))
    assert goal["goal"] == "Primo cliente che paga"
    assert goal["upcoming"] is True
    assert len(goal["year_goals"]) == 3


def test_after_the_plan_year_there_is_no_goal():
    assert month_goal(date(2028, 1, 1)) is None
