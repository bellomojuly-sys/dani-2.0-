"""The morning message (D2-061, short since D2-078): a pure function of the dashboard state."""

from datetime import date

from briefing import build_briefing
from motivation import sentence_for


def _event(today, start, end, title, all_day=False):
    return {"title": title, "start": f"{today}T{start}:00+01:00", "end": f"{today}T{end}:00+01:00", "all_day": all_day}


def _state(today, **extra):
    base = {
        "today": today,
        "events": [
            _event(today, "13:00", "16:00", "AMEXIO · AMX-09 + AMX-10 parte 1"),
            _event(today, "09:00", "12:00", "Applied GenAI"),
            _event(today, "00:00", "23:59", "Deadline Betsy", all_day=True),
            _event("2030-01-01", "09:00", "10:00", "Domani"),
        ],
        "tasks": [{"title": "Betsy · G00 Foundations", "deadline": "2026-11-28"},
                  {"title": "AMX-09 Case model", "deadline": "2026-11-28"}, {"title": "T2", "deadline": None}],
        "cycle": {"phase": "ovulatoria", "hint": "Picco di energia: chiamate, presentazioni, cose sociali."},
    }
    base.update(extra)
    return base


def test_the_morning_message_is_the_day_in_time_order_then_what_matters_and_the_cycle():
    note = build_briefing(_state("2026-11-30"))
    assert note["title"] == "Buongiorno Giulia · lunedì 30 novembre"
    assert "Buongiorno" not in note["text"]  # her 2 Dec: the greeting came twice
    assert note["text"] == (
        "Tutto il giorno: Deadline Betsy\n"
        "09:00 Applied GenAI\n"
        "13:00 AMEXIO · AMX-09 + AMX-10 parte 1\n\n"
        "La cosa che conta oggi: AMX-09 Case model (era per il 28/11).\n"
        "Ciclo: fase ovulatoria (stima). Picco di energia: chiamate, presentazioni, cose sociali.\n\n"
        + sentence_for(date(2026, 11, 30)))


def test_a_deadline_within_a_week_is_named_and_a_far_one_is_not():
    soon = build_briefing(_state("2026-11-30", tasks=[{"title": "AMX-10", "deadline": "2026-12-05"}]))["text"]
    assert "La cosa che conta oggi: AMX-10 (scade il 5/12)." in soon
    far = build_briefing(_state("2026-11-30", tasks=[{"title": "AMX-10", "deadline": "2026-12-18"}]))["text"]
    assert "La cosa che conta oggi: AMX-10." in far


def test_a_task_without_a_block_today_is_not_what_matters():
    # Her 2 Dec: "Betsy non è neanche in programma", yet the message named Betsy.
    events = [_event("2026-12-02", "11:00", "12:00", "siti gianlu"),
              _event("2026-12-02", "14:00", "16:00", "AMEXIO · Integrare il database di Stylianos"),
              _event("2026-12-02", "17:00", "22:00", "Werken bij Arizona Tex Mex: Arizona tex mex")]
    tasks = [{"title": "Betsy · G01 One agent", "deadline": "2026-12-05"},
             {"title": "Integrare il database di Stylianos", "deadline": None}]
    text = build_briefing(_state("2026-12-02", events=events, tasks=tasks, cycle=None))["text"]
    assert "Betsy" not in text
    assert "La cosa che conta oggi: Integrare il database di Stylianos." in text
    nothing = build_briefing(_state("2026-12-02", events=events, tasks=tasks[:1], cycle=None))["text"]
    assert "La cosa che conta" not in nothing  # no task in today's calendar: no line


def test_two_overlapping_events_are_flagged_but_a_block_a_lezione_is_not():
    events = [_event("2026-11-30", "09:00", "12:00", "Applied GenAI"),
              _event("2026-11-30", "09:00", "10:00", "TALK PORTFOGLIO"),
              _event("2026-11-30", "10:00", "12:00", "AMEXIO a lezione · AMX-08")]
    text = build_briefing(_state("2026-11-30", events=events))["text"]
    assert "⚠ «TALK PORTFOGLIO» delle 09:00 è sopra «Applied GenAI»." in text
    assert text.count("⚠") == 1


def test_an_empty_day_says_so_and_missing_parts_are_left_out():
    text = build_briefing(_state("2026-11-25", events=[], tasks=[], cycle=None))["text"]
    assert text == "Oggi il calendario è vuoto.\n\n" + sentence_for(date(2026, 11, 25))


def test_sunday_is_rest_without_a_task_to_push():
    text = build_briefing(_state("2026-11-29", events=[]))["text"]
    assert "Oggi è domenica: riposo." in text and "La cosa che conta" not in text


def test_the_old_noise_is_gone():
    text = build_briefing(_state("2026-11-30"), {"this_focus": "AMEXIO"}, {"yesterday": {"energy": 1}})["text"]
    for gone in ("Domani", "Blocchi proposti", "Le priorità", "focus", "come stai", "Ieri"):
        assert gone not in text
    assert len(text.splitlines()) <= 10


def test_the_sentence_of_the_day_is_the_last_line_every_day_sunday_included():
    # D2-132, her 15 Dec: a motivational sentence with the morning plan, every day.
    for today in ("2026-11-29", "2026-11-30", "2026-12-01"):  # a Sunday, a Monday, a Tuesday
        text = build_briefing(_state(today))["text"]
        assert text.splitlines()[-1] == sentence_for(date.fromisoformat(today))
        assert text.splitlines()[-2] == ""  # a blank line keeps it apart from the plan
