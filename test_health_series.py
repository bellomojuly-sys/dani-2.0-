"""D2-139: the series of the Salute charts, from fixed measures rows and fixed dates."""

from datetime import date

import pytest

from cycle import CycleSettings
from health_series import build_series, period_range, phase_runs

TODAY = date(2026, 12, 16)  # a Wednesday


def row(day, name, value, source="app"):
    return {"day": day, "name": name, "value": value, "source": source}


def test_the_week_is_monday_to_sunday():
    assert period_range(TODAY, "week") == (date(2026, 12, 14), date(2026, 12, 20))


def test_the_month_is_the_calendar_month():
    assert period_range(TODAY, "month") == (date(2026, 12, 1), date(2026, 12, 31))
    assert period_range(date(2027, 2, 10), "month") == (date(2027, 2, 1), date(2027, 2, 28))


def test_a_chosen_period_is_read_from_two_dates():
    assert period_range(TODAY, "custom", "2026-11-01", "2026-11-30") == (date(2026, 11, 1), date(2026, 11, 30))


@pytest.mark.parametrize("period, start, end", [
    ("year", None, None),                     # unknown period
    ("custom", "2026-12-10", "2026-12-01"),   # end before start
    ("custom", "ieri", "2026-12-01"),         # not a date
    ("custom", None, None),                   # no dates
    ("custom", "2025-01-01", "2026-12-31"),   # longer than a year
])
def test_a_wrong_period_is_refused(period, start, end):
    with pytest.raises(ValueError):
        period_range(TODAY, period, start, end)


def test_each_day_has_its_values_and_a_missing_value_is_none_not_zero():
    rows = [row("2026-12-14", "sleep_hours", 7.5), row("2026-12-14", "energy", 4, "diary"),
            row("2026-12-15", "pages", 25)]
    series = build_series(rows, date(2026, 12, 14), date(2026, 12, 20), TODAY)
    monday, tuesday, wednesday = series["days"][:3]
    assert (monday["sleep"], monday["energy"], monday["pages"]) == (7.5, 4, None)
    assert (tuesday["sleep"], tuesday["energy"], tuesday["pages"]) == (None, None, 25)
    assert wednesday["sleep"] is None and wednesday["future"] is False
    assert len(series["days"]) == 7


def test_days_after_today_carry_no_values_and_are_not_counted():
    rows = [row("2026-12-14", "sleep_hours", 6), row("2026-12-18", "sleep_hours", 9)]  # a future row is ignored
    series = build_series(rows, date(2026, 12, 14), date(2026, 12, 20), TODAY)
    friday = series["days"][4]
    assert friday["future"] is True and friday["sleep"] is None and friday["supplements"] is None
    assert series["summary"]["days_elapsed"] == 3
    assert (series["summary"]["sleep_avg"], series["summary"]["sleep_nights"]) == (6, 1)


def test_her_own_sleep_wins_over_fitbit_and_fitbit_fills_a_gap():
    rows = [row("2026-12-14", "sleep_hours", 6.2, "fitbit"), row("2026-12-14", "sleep_hours", 7, "app"),
            row("2026-12-15", "sleep_hours", 5.5, "fitbit")]
    days = build_series(rows, date(2026, 12, 14), date(2026, 12, 15), TODAY)["days"]
    assert [d["sleep"] for d in days] == [7, 5.5]


def test_averages_and_pages_total_use_only_saved_days():
    rows = [row("2026-12-01", "sleep_hours", 8), row("2026-12-02", "sleep_hours", 6),
            row("2026-12-01", "energy", 2, "diary"), row("2026-12-03", "energy", 5, "diary"),
            row("2026-12-01", "pages", 10), row("2026-12-02", "pages", 25)]
    summary = build_series(rows, date(2026, 12, 1), date(2026, 12, 31), TODAY)["summary"]
    assert (summary["sleep_avg"], summary["energy_avg"], summary["pages_total"]) == (7, 3.5, 35)
    assert summary["days_elapsed"] == 16


def test_supplements_count_per_day_and_every_day_taken():
    rows = [row("2026-12-14", "supplement:creatina", 1), row("2026-12-14", "supplement:omega 3", 1),
            row("2026-12-15", "supplement:creatina", 1), row("2026-12-15", "supplement:omega 3", 0),
            row("2026-12-16", "supplement:vecchio", 1)]  # no longer in her list
    series = build_series(rows, date(2026, 12, 14), date(2026, 12, 20), TODAY, supplement_names=["Creatina", "Omega 3"])
    assert [d["supplements"] for d in series["days"][:3]] == [2, 1, 0]
    summary = series["summary"]
    assert summary["supplements"] == [{"name": "Creatina", "days": 2}, {"name": "Omega 3", "days": 1}]
    assert summary["supplements_all_days"] == 1


def test_an_empty_supplement_list_never_counts_a_day_as_all_taken():
    series = build_series([], date(2026, 12, 14), date(2026, 12, 16), TODAY)
    assert series["summary"]["supplements_all_days"] == 0


def test_the_saved_phase_wins_and_the_estimate_fills_the_other_days():
    cycle = CycleSettings(start=date(2026, 12, 1), cycle_length=28, period_length=5, confirmed=True)
    rows = [row("2026-12-14", "cycle_phase", 1)]  # saved with the sleep: mestruale
    days = build_series(rows, date(2026, 12, 14), date(2026, 12, 15), TODAY, cycle)["days"]
    assert [d["phase"] for d in days] == ["mestruale", "ovulatoria"]


def test_without_cycle_settings_the_phase_is_none():
    days = build_series([], date(2026, 12, 14), date(2026, 12, 14), TODAY)["days"]
    assert days[0]["phase"] is None
    assert phase_runs(days) == []


def test_energy_by_phase_and_the_phase_timeline():
    cycle = CycleSettings(start=date(2026, 12, 1), cycle_length=28, period_length=5, confirmed=True)
    rows = [row("2026-12-04", "energy", 2, "diary"), row("2026-12-05", "energy", 4, "diary"),
            row("2026-12-06", "energy", 5, "diary")]
    series = build_series(rows, date(2026, 12, 4), date(2026, 12, 7), TODAY, cycle)
    assert series["summary"]["energy_by_phase"] == {"mestruale": 3, "follicolare": 5}
    assert series["phases"] == [{"phase": "mestruale", "start": "2026-12-04", "end": "2026-12-05"},
                                {"phase": "follicolare", "start": "2026-12-06", "end": "2026-12-07"}]
