"""The goal of the month at the top of "Oggi" (her 15 Dec).

The goals come from her document "Piano 2027 di Giulia" (Claude artifact, 12 Dec):
three main goals for the year and one goal per month. Each month the card shows
that month's goal by itself; before January 2027 it shows January's, as the next one.
When she changes the plan, this table is updated with it.
"""

YEAR = 2027

YEAR_GOALS = [
    "MG: 8 clienti fissi e 3.000 € al mese in due entro dicembre",
    "Corpo: 6 kg in meno e le trazioni in palestra",
    "Corsi: almeno 2 completati (Python Essentials 1 e 2)",
]

MONTH_NAMES = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno",
               "luglio", "agosto", "settembre", "ottobre", "novembre", "dicembre"]

MONTH_GOALS = {
    1: "Primo cliente che paga",
    2: "Python Essentials 1 finito (entro il 7)",
    3: "2 clienti fissi",
    4: "Python Essentials 2 finito",
    5: "3 kg in meno",
    6: "3 clienti fissi",
    7: "Prima trazione da sola",
    8: "4 clienti fissi, poi ferie",
    9: "5 clienti fissi",
    10: "6 kg in meno e 3 trazioni di fila",
    11: "7 clienti fissi",
    12: "8 clienti fissi",
}


def month_goal(today):
    """{"month", "goal", "upcoming", "year_goals"} for ``today``; None after the plan's year.

    ``upcoming`` is True before the plan starts: the goal shown is January's."""
    if today.year > YEAR:
        return None
    month = today.month if today.year == YEAR else 1
    return {
        "month": f"{MONTH_NAMES[month - 1]} {YEAR}",
        "goal": MONTH_GOALS[month],
        "upcoming": today.year < YEAR,
        "year_goals": YEAR_GOALS,
    }
