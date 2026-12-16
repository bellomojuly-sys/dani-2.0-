"""D2-139: the series behind the charts of the "Salute" page.

Her 15 Dec: sleep, energy, pages and supplements by week, switchable to the
month or a chosen period; each value coloured by the cycle phase of its day.
Her details: sleep — the hours slept; supplements — how many taken, whether
every day; energy — a line over time with the cycle phases as a timeline.

Everything here is a pure function of the ``measures`` rows (Supabase or the
process copy), so it is tested without a server or a clock:

  - ``period_range`` turns "week" / "month" / a chosen period into two dates;
  - ``build_series`` turns the rows into one entry per day plus a summary.

A day without a saved value has ``None``, never an invented 0: the chart
leaves a gap there. Days after today are in the list (the week has 7 days)
but carry no values and are not counted in any average.

The phase of a day is the one saved with the sleep that day (``cycle_phase``,
1 mestruale … 5 in arrivo, D2-134); without it, the phase estimated from her
cycle settings; without settings, None.
"""

import calendar
from datetime import date, timedelta

from cycle import estimate_phase
from sleep import HOURS_NAME, PHASE_NAME, PHASES
from supplements import MEASURE_PREFIX

PERIODS = ("week", "month", "custom")
MAX_DAYS = 366
ENERGY_NAME = "energy"
PAGES_NAME = "pages"
# The same night can come from the slider and from Fitbit: her own value wins.
SLEEP_SOURCES = ("app", "fitbit")


def period_range(today, period="week", start=None, end=None):
    """(first day, last day) of the period; ValueError for a wrong period.

    week = Monday to Sunday of today's week; month = today's calendar month;
    custom = ``start`` to ``end`` (dates or ISO text), at most a year."""
    if period == "week":
        monday = today - timedelta(days=today.weekday())
        return monday, monday + timedelta(days=6)
    if period == "month":
        last = calendar.monthrange(today.year, today.month)[1]
        return today.replace(day=1), today.replace(day=last)
    if period != "custom":
        raise ValueError(f"il periodo deve essere uno di {', '.join(PERIODS)}")
    try:
        first = start if isinstance(start, date) else date.fromisoformat(str(start))
        last = end if isinstance(end, date) else date.fromisoformat(str(end))
    except ValueError:
        raise ValueError("servono due date AAAA-MM-GG, dal … al …") from None
    if last < first:
        raise ValueError("la data di fine viene prima di quella di inizio")
    if (last - first).days + 1 > MAX_DAYS:
        raise ValueError(f"al massimo {MAX_DAYS} giorni")
    return first, last


def _day(row):
    return date.fromisoformat(str(row["day"])[:10])


def _average(values):
    return round(sum(values) / len(values), 1) if values else None


def _phase_estimate(day, cycle_settings):
    if cycle_settings is None:
        return None
    return estimate_phase(day, cycle_settings)["phase"]


def build_series(rows, first, last, today, cycle_settings=None, supplement_names=()):
    """One entry per day from ``first`` to ``last`` and a summary.

    ``rows`` are measures rows {"day", "name", "value", "source"};
    ``supplement_names`` is her current list (the measure of each is
    ``supplement:<name>`` in lower case)."""
    by_day = {}
    for row in rows:
        day = _day(row)
        if first <= day <= last and day <= today:
            by_day.setdefault(day, []).append(row)

    wanted = {name: MEASURE_PREFIX + " ".join(name.split()).casefold() for name in supplement_names}
    days = []
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        found = by_day.get(day, [])
        sleep = None
        for source in SLEEP_SOURCES:
            values = [float(r["value"]) for r in found if r["name"] == HOURS_NAME and r.get("source") == source]
            if values:
                sleep = values[-1]
                break
        energy = [float(r["value"]) for r in found if r["name"] == ENERGY_NAME]
        pages = [float(r["value"]) for r in found if r["name"] == PAGES_NAME]
        taken = sorted({r["name"] for r in found if r["name"].startswith(MEASURE_PREFIX) and float(r["value"]) >= 1})
        saved_phase = [int(float(r["value"])) for r in found if r["name"] == PHASE_NAME]
        place = saved_phase[-1] if saved_phase else None
        phase = PHASES[place - 1] if place and 1 <= place <= len(PHASES) else _phase_estimate(day, cycle_settings)
        future = day > today
        days.append({
            "day": day.isoformat(),
            "future": future,
            "phase": phase,
            "sleep": sleep,
            "energy": energy[-1] if energy else None,
            "pages": int(sum(pages)) if pages else None,
            "supplements": None if future else len([name for name in taken if name in wanted.values()]),
        })

    past = [d for d in days if not d["future"]]
    sleep_values = [d["sleep"] for d in past if d["sleep"] is not None]
    energy_values = [d["energy"] for d in past if d["energy"] is not None]
    by_phase = {}
    for d in past:
        if d["energy"] is not None and d["phase"]:
            by_phase.setdefault(d["phase"], []).append(d["energy"])
    taken_days = {name: sum(1 for d in past if measure in _taken_names(by_day.get(date.fromisoformat(d["day"]), [])))
                  for name, measure in wanted.items()}
    count = len(wanted)
    return {
        "start": first.isoformat(),
        "end": last.isoformat(),
        "days": days,
        "phases": phase_runs(days),
        "summary": {
            "days_elapsed": len(past),
            "sleep_avg": _average(sleep_values),
            "sleep_nights": len(sleep_values),
            "energy_avg": _average(energy_values),
            "energy_by_phase": {phase: _average(values) for phase, values in by_phase.items()},
            "pages_total": sum(d["pages"] for d in past if d["pages"] is not None),
            "supplements": [{"name": name, "days": taken_days[name]} for name in supplement_names],
            # every supplement of her list ticked that day; with an empty list nothing is counted
            "supplements_all_days": sum(1 for d in past if count and d["supplements"] == count),
        },
    }


def _taken_names(rows):
    return {r["name"] for r in rows if r["name"].startswith(MEASURE_PREFIX) and float(r["value"]) >= 1}


def phase_runs(days):
    """The timeline above the energy line: [{"phase", "start", "end"}] for each run of equal phases."""
    runs = []
    for d in days:
        if runs and runs[-1]["phase"] == d["phase"]:
            runs[-1]["end"] = d["day"]
        else:
            runs.append({"phase": d["phase"], "start": d["day"], "end": d["day"]})
    return [run for run in runs if run["phase"]]
