"""D2-080: the week review on her real case of 30 Nov (titles as in her calendar and Notion)."""

from datetime import date, datetime

from models import AMSTERDAM, Event, Task
from week_review import codes, describe_review, review_week

TODAY = date(2026, 11, 30)


def block(day, hour, title, calendar="studio", month=12):
    start = datetime(2026, month, day, hour, tzinfo=AMSTERDAM)
    return Event(calendar=calendar, title=title, start=start, end=start.replace(hour=hour + 2))


def task(title, deadline=None, status="Not Started"):
    return Task(id=title, title=title, status=status, deadline=deadline)


EVENTS = [
    block(30, 16, "Betsy · G00 · chiudere l'argomento + Decision Log", month=11),  # today: not reviewed
    block(1, 9, "Betsy · G01 One agent (studio + build)"),
    block(2, 9, "AMEXIO · Integrare il database di Stylianos"),
    block(2, 12, "AMEXIO a lezione · BE-17b · prova di integrazione con Robin e Daniel"),
    block(5, 10, "Betsy · G00 · ripasso"),  # G00 is Done: an old block
    block(7, 9, "AMEXIO · AX-068→069 · casi limite: buchi e cancellazioni"),
    block(8, 13, "AMEXIO a lezione · AX-070 · messaggi di errore con ID e campo (Gate M13)"),
    block(7, 14, "MG · meeting con Micaela (dal vivo)"),  # no code: never called old
    block(3, 9, "Applied GenAI", calendar="Università"),  # not a study block
]
TASKS = [
    task("Betsy · G01 One agent", date(2026, 12, 5), "In Progress"),
    task("Betsy · G02 MCP + RAG", date(2026, 12, 12)),
    task("BE-17b · AMEXIO · Integrare con la piattaforma di Robin", date(2026, 12, 14)),
    task("AMEXIO · Integrare il database di Stylianos", date(2026, 12, 14)),
    task("AMEXIO · Integrare la dashboard di monitoring di Mike", date(2026, 12, 14)),
    task("Betsy · G03 Measure (V1 · check-in 3)", date(2026, 12, 18)),  # beyond two weeks
    task("Candidatura portale: NIBC"),  # no deadline
]


def test_codes_are_task_codes_only():
    assert codes("AMEXIO · AX-068→069 · BE-17b, G01, D2-074 alle 9:30") == {"AX-068", "BE-17b", "G01", "D2-074"}


def test_her_30_november_review():
    review = review_week(TODAY, EVENTS, TASKS)
    assert [b.title[:22] for b in review["old"]] == ["Betsy · G00 · ripasso", "AMEXIO · AX-068→069 · ",
                                                     "AMEXIO a lezione · AX-"]
    assert review["empty_days"] == [date(2026, 12, 3), date(2026, 12, 4), date(2026, 12, 5)]
    assert [t.title for t in review["unplanned"]] == ["Betsy · G02 MCP + RAG",
                                                      "AMEXIO · Integrare la dashboard di monitoring di Mike"]


def test_a_block_whose_code_is_open_is_current_and_fills_its_day():
    review = review_week(TODAY, [block(3, 9, "Betsy · G02 · RAG")], TASKS)
    assert review["old"] == [] and date(2026, 12, 3) not in review["empty_days"]
    assert "Betsy · G02 MCP + RAG" not in [t.title for t in review["unplanned"]]


def test_the_review_in_words():
    lines = describe_review(review_week(TODAY, EVENTS, TASKS))
    assert lines[0].startswith("Blocchi vecchi (il loro task non è più aperto): Betsy · G00 · ripasso (sab 5/12);")
    assert lines[1] == "Giorni senza blocchi: gio 3/12, ven 4/12, sab 5/12."
    assert lines[2] == ("Task con scadenza entro due settimane senza un blocco: Betsy · G02 MCP + RAG (scade 12/12); "
                        "AMEXIO · Integrare la dashboard di monitoring di Mike (scade 14/12).")


def test_nothing_changed_gives_no_lines():
    full = [block(d, 9, "Betsy · G01 One agent") for d in (1, 2, 3, 4, 5, 7)]
    assert describe_review(review_week(TODAY, full, [task("Betsy · G01 One agent", date(2026, 12, 5))])) == []
