"""Estimate the current phase of Giulia's menstrual cycle.

With a hormonal IUD the start day is not precise, so this is an *estimate*:
it starts from the start date she enters (expected or real), the mean cycle
length and the mean period length, and says which phase today probably falls
in. ``confirmed`` tells whether the start date really happened or is only
expected; while it is not confirmed and the date has passed, the answer says
"expected, not started yet" instead of pretending to know.

A pure function: same inputs, same answer, testable without a clock.
"""

from datetime import date, timedelta

from pydantic import BaseModel, Field

# What each phase usually means for planning (shown under the phase name).
HINTS = {
    "mestruale": "Energia più bassa e crampi probabili: blocchi corti, niente allenamenti pesanti.",
    "follicolare": "Energia in salita: buon momento per il lavoro difficile e gli allenamenti intensi.",
    "ovulatoria": "Picco di energia: chiamate, presentazioni, cose sociali.",
    "luteale": "Energia in calo verso la fine: tieni margine e chiudi le cose aperte.",
    "in arrivo": "Il ciclo è atteso a breve: possibili crampi e meno energia, tieni la giornata leggera.",
}


class CycleSettings(BaseModel):
    """What Giulia enters in Settings. Lengths are in days."""

    start: date
    cycle_length: int = Field(default=28, ge=20, le=45)
    period_length: int = Field(default=5, ge=2, le=10)
    confirmed: bool = False


def _phase_of_day(day, settings):
    """The phase of cycle day ``day`` (1 = first day of the period)."""
    ovulation = settings.cycle_length - 14  # the luteal phase is ~14 days long
    if day <= settings.period_length:
        phase = "mestruale"
    elif day < ovulation - 1:
        phase = "follicolare"
    elif day <= ovulation + 1:
        phase = "ovulatoria"
    else:
        phase = "luteale"
    if settings.cycle_length - day < 3 and phase == "luteale":
        phase = "in arrivo"
    return phase


def _phase_days(day, settings):
    """D2-133: the first and last cycle day of the phase that ``day`` is in.

    Found with the same rule as the phase itself (``_phase_of_day``), walking
    back and forward while the phase stays the same, so the dates can never
    disagree with the phase name."""
    phase = _phase_of_day(day, settings)
    first = last = day
    while first > 1 and _phase_of_day(first - 1, settings) == phase:
        first -= 1
    while last < settings.cycle_length and _phase_of_day(last + 1, settings) == phase:
        last += 1
    return first, last


def estimate_phase(today, settings):
    """Return {"phase", "day", "late_days", "hint", "estimated", "next_start",
    "phase_start", "phase_end"} for ``today``.

    ``phase_start`` and ``phase_end`` (D2-133) are the dates of the current
    phase. For a period that is due but not confirmed, the phase began three
    days before the expected start and its end is unknown (None): it ends
    when she says the period has started.

    ``day`` is the cycle day (1 = first day of the period). When the start is
    only expected (not confirmed) and is today or already past, the phase is
    "in arrivo": the period is due but has not been confirmed, so we do not
    count days of a period that may not have begun. When the start is in the
    future, we count back one cycle from it.
    """
    start = settings.start
    if not settings.confirmed and start <= today:
        late = (today - start).days
        return {
            "phase": "in arrivo",
            "day": None,
            "late_days": late,
            "hint": HINTS["in arrivo"],
            "estimated": True,
            "next_start": start,
            "phase_start": start - timedelta(days=3),
            "phase_end": None,
        }
    while start > today:  # a future start: the current cycle began one length earlier
        start -= timedelta(days=settings.cycle_length)
    day = (today - start).days % settings.cycle_length + 1
    phase = _phase_of_day(day, settings)
    cycles_done = (today - start).days // settings.cycle_length
    next_start = start + timedelta(days=settings.cycle_length * (cycles_done + 1))
    first, last = _phase_days(day, settings)
    return {
        "phase": phase,
        "day": day,
        "late_days": 0,
        "hint": HINTS[phase],
        # A confirmed start is a fact only for its own cycle: every later cycle
        # is counted forward from it, so it is an estimate again.
        "estimated": not settings.confirmed or cycles_done > 0,
        "next_start": next_start,
        "phase_start": today - timedelta(days=day - first),
        "phase_end": today + timedelta(days=last - day),
    }


def low_energy_day(day, settings):
    """D2-126, her planner rules: the days of the period and the ones just
    before it ("in arrivo") are light days, no High Focus work. A start she
    has not confirmed counts only for the period length after it: after that
    Dani stops assuming."""
    if not settings.confirmed and settings.start <= day:
        return day < settings.start + timedelta(days=settings.period_length)
    return estimate_phase(day, settings)["phase"] in ("mestruale", "in arrivo")
