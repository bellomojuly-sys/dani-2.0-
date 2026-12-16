"""D2-146: the evening question "oggi ti dovrebbe arrivare il ciclo".

Her 15 Dec: with the IUD she does not always notice the start. From the
expected day on, every evening with the evening check-in, Dani asks on
Telegram whether it started, with two buttons: "È partito" (today becomes the
confirmed start and goes into the history, D2-147) and "Non ancora" (asked
again the next evening, with the days late), until it starts.

The expected day comes from her cycle settings: a start not confirmed yet is
itself the expected day; a confirmed start expects the next one a cycle length
later. Pure functions: same inputs, same answer, no clock.
"""

from datetime import timedelta

STARTED, NOT_YET = "p:started", "p:not_yet"
BUTTONS = [("È partito", STARTED), ("Non ancora", NOT_YET)]


def period_due(today, cycle):
    """{"expected", "late_days"} when the period is expected today or is late, else None."""
    if cycle is None:
        return None
    expected = cycle.start if not cycle.confirmed else cycle.start + timedelta(days=cycle.cycle_length)
    if today < expected:
        return None
    return {"expected": expected, "late_days": (today - expected).days}


def period_question(due, say_date):
    """The text of the evening question; ``say_date(date)`` writes a date in Italian."""
    if due["late_days"] == 0:
        return "Oggi ti dovrebbe arrivare il ciclo: fammi sapere se parte."
    days = "1 giorno" if due["late_days"] == 1 else f"{due['late_days']} giorni"
    return f"Il ciclo era atteso {say_date(due['expected'])}: {days} di ritardo. Fammi sapere se parte."
