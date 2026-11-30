"""D2-071: the plan as one message, with a verdict computed by code.
D2-074: the reasoning comes first, whole."""

from datetime import datetime

import pytest

from models import AMSTERDAM, Event
from plan_message import (CUT_DAYS, MESSAGE_CHARS, REASONING_CHARS, describe_plan, plan_reasoning,
                          short_title, verdict)
from propose import BlockProposal


def at(day, hour, minute=0):
    return datetime(2026, 12, day, hour, minute, tzinfo=AMSTERDAM)


def block(title, day, hour, end_hour, warnings=()):
    return BlockProposal(id=title, title=title, start=at(day, hour), end=at(day, end_hour), warnings=list(warnings))


ROW_FINE = {"deadline": "2026-12-04", "titles": ["Betsy"], "status": "in linea", "missing_minutes": 0}


def test_everything_fits_says_tranquilla():
    assert verdict([block("A", 1, 10, 11)], [ROW_FINE]) == (True, "✅ Tranquilla, riesci a fare tutto.")


def test_a_tight_deadline_still_fits():
    assert verdict([block("A", 1, 10, 11)], [{**ROW_FINE, "status": "stretta"}])[0] is True


def test_a_block_with_a_warning_is_not_fine():
    fine, line = verdict([block("A", 1, 10, 11, ["si sovrappone a «Turno»"]), block("B", 1, 12, 13)], [])
    assert fine is False and line == "⚠️ Attenta: 1 blocco ha un problema (segnato ⚠)."


def test_two_flagged_blocks_use_the_plural():
    blocks = [block("A", 1, 10, 11, ["x"]), block("B", 1, 12, 13, ["y"])]
    assert "2 blocchi hanno un problema" in verdict(blocks, [])[1]


def test_a_deadline_at_risk_says_how_much_is_missing():
    row = {**ROW_FINE, "status": "a rischio", "missing_minutes": 90}
    assert verdict([block("A", 1, 10, 11)], [row]) == (False, "⚠️ Attenta: entro il 04/12 (Betsy) mancano 1.5 h.")


def test_a_past_deadline_is_not_fine():
    row = {**ROW_FINE, "status": "scaduta", "titles": ["Report", "Slide", "Terzo"]}
    assert verdict([], [row]) == (False, "⚠️ Attenta: Report, Slide è già scaduto.")


def test_without_the_forecast_the_verdict_does_not_promise_the_deadlines():
    fine, line = verdict([block("A", 1, 10, 11)], [], forecast_error="calendar down")
    assert fine is True and "Tranquilla" not in line and "non le ho potute controllare" in line


def test_short_title_cuts_long_titles_and_keeps_short_ones():
    assert short_title("  AMEXIO   report ") == "AMEXIO report"
    long = short_title("Studiare il capitolo tre del libro di machine learning")
    assert len(long) == 32 and long.endswith("…")


def test_the_message_starts_with_the_reasoning_then_the_verdict_then_every_day_in_time_order():
    events = [
        Event(calendar="lavoro", title="Turno", start=at(2, 17), end=at(2, 23)),
        Event(calendar="personale", title="Palestra", start=at(2, 8), end=at(2, 9)),
        Event(calendar="personale", title="Compleanno mamma", start=at(2, 0), end=at(3, 0), all_day=True),
        Event(calendar="personale", title="Dentista", start=at(5, 9), end=at(5, 10)),  # a day without blocks
    ]
    blocks = [block("Lettura", 2, 14, 15, ["finisce dopo le 16:00"]), block("Betsy", 1, 10, 12)]
    text = describe_plan(blocks, events, "✅ ok", "Chief, focus AMEXIO.\nBetsy martedì.")
    assert text == (
        "Chief, focus AMEXIO.\nBetsy martedì.\n\n"
        "✅ ok\n\n"
        "Mar 1/12\n10:00–12:00 🆕 Betsy\n\n"
        "Mer 2/12\ntutto il giorno · Compleanno mamma\n08:00–09:00 Palestra\n14:00–15:00 🆕 Lettura\n"
        "   ⚠ finisce dopo le 16:00\n17:00–23:00 Turno")


def test_without_a_reasoning_the_message_starts_with_the_verdict():
    assert describe_plan([block("Betsy", 1, 10, 12)], [], "✅ ok") == "✅ ok\n\nMar 1/12\n10:00–12:00 🆕 Betsy"


def test_the_reasoning_keeps_its_lines_and_squeezes_spaces_and_blank_runs():
    raw = "  Chief,   tre cose.\n\n\n\n- AMEXIO prima\n- Betsy   martedì  \n"
    assert plan_reasoning({"reasoning": raw}) == "Chief, tre cose.\n\n- AMEXIO prima\n- Betsy martedì"


def test_without_the_reasoning_field_the_models_text_is_used():
    assert plan_reasoning({"blocks": []}, "Ecco perché.") == "Ecco perché."
    assert plan_reasoning({"reasoning": "   "}, "Ecco perché.") == "Ecco perché."


@pytest.mark.parametrize("arguments, text", [({"blocks": []}, ""), ({"reasoning": " \n "}, None), ("not a dict", "  ")])
def test_a_plan_without_any_reason_is_refused(arguments, text):
    with pytest.raises(ValueError, match="perché"):
        plan_reasoning(arguments, text)


def test_an_endless_reasoning_is_cut():
    reasoning = plan_reasoning({"reasoning": "parola " * 1000})
    assert len(reasoning) == REASONING_CHARS and reasoning.endswith("…")


def test_a_very_long_plan_keeps_the_whole_reasoning_and_cuts_the_days_under_the_telegram_limit():
    blocks = [block("x" * 30 + str(i), 1 + i % 28, 10, 11, ["un avviso lungo " * 5]) for i in range(60)]
    reasoning = "Chief, " + "focus su AMEXIO. " * 100
    text = describe_plan(blocks, [], "v", reasoning.strip())
    assert len(text) <= MESSAGE_CHARS
    assert text.startswith(reasoning.strip() + "\n\nv\n\nMar 1/12")
    assert text.endswith("\n\n" + CUT_DAYS)


def test_the_tool_asks_for_three_short_fields_before_the_blocks():
    from propose import PROPOSE_PLAN_SCHEMA

    parameters = PROPOSE_PLAN_SCHEMA["function"]["parameters"]
    assert parameters["required"] == ["focus", "slips", "blocks"]
    assert "25 words" in parameters["properties"]["focus"]["description"]


# --- D2-088: short, and laid out the same way every time ------------------------------


def test_the_three_fields_become_three_labelled_lines():
    arguments = {"focus": "solo G01 building (scade sab 5/12), sessioni corte perché sei a 1/5.",
                 "slips": "Stylianos, dashboard Mike e candidature alla settimana del 7/12",
                 "done": "G00, ASML, N8N, BR-09", "blocks": []}
    assert plan_reasoning(arguments) == (
        "Questa settimana: solo G01 building (scade sab 5/12), sessioni corte perché sei a 1/5.\n"
        "Slitta: Stylianos, dashboard Mike e candidature alla settimana del 7/12.\n"
        "Fatto: G00, ASML, N8N, BR-09.")


def test_done_is_optional_and_a_long_field_is_cut_on_a_word():
    reasoning = plan_reasoning({"focus": "AMEXIO " * 80, "slips": "Betsy  al  7"})
    first, second = reasoning.splitlines()
    assert first.endswith("AMEXIO….") and len(first) <= len("Questa settimana: ") + 241
    assert second == "Slitta: Betsy al 7."


def test_the_old_blocks_are_one_short_line_with_count_days_and_codes():
    from plan_message import OldBlock, describe_removal

    old = [OldBlock(key=f"k{n}", title=title, start=datetime(2026, 12, day, 9, tzinfo=AMSTERDAM))
           for n, (title, day) in enumerate([("AMEXIO · AX-068→069 · casi limite", 7), ("AMEXIO · AX-070 · errori", 8),
                                              ("AMEXIO · AX-072 · parte 2", 9)])]
    assert describe_removal(old) == "Tolgo 3 blocchi vecchi (7–9/12): AX-068, AX-070, AX-072."
    no_code = [OldBlock(key="k", title="Ripasso vecchio", start=datetime(2026, 12, 7, 9, tzinfo=AMSTERDAM))]
    assert describe_removal(no_code) == "Tolgo 1 blocco vecchio (7/12): Ripasso vecchio."
    assert describe_removal([]) == ""


def test_a_done_that_says_nothing_is_left_out():
    assert plan_reasoning({"focus": "G01", "slips": "AMEXIO al 7", "done": "Niente di nuovo da segnare"}) == (
        "Questa settimana: G01.\nSlitta: AMEXIO al 7.")
