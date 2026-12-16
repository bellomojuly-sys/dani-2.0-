"""D2-142: the sections of the "Salute" page. No clock: today is passed in."""

from datetime import date

from cycle import CycleSettings
from health import health_sections

TODAY = date(2026, 12, 15)


def test_the_sections_are_in_her_order():
    keys = [section["key"] for section in health_sections(TODAY, None)]
    assert keys == ["sonno", "energia", "integratori", "ciclo", "allenamenti", "corsi", "passi", "lettura"]


def test_a_section_without_data_has_a_placeholder_and_no_numbers():
    for section in health_sections(TODAY, None):
        assert section["data"] is None
        assert section["placeholder"]  # she reads why it is empty


def test_the_cycle_section_has_todays_phase_with_its_dates():
    settings = CycleSettings(start=date(2026, 12, 9), confirmed=True)  # 15 Dec is day 7
    cycle = next(s for s in health_sections(TODAY, settings) if s["key"] == "ciclo")
    assert cycle["placeholder"] is None
    assert (cycle["data"]["phase"], cycle["data"]["phase_start"], cycle["data"]["phase_end"]) == (
        "follicolare", "2026-12-14", "2026-12-20")


def test_a_late_period_keeps_no_end_date_on_the_page():
    cycle = next(s for s in health_sections(TODAY, CycleSettings(start=date(2026, 12, 13))) if s["key"] == "ciclo")
    assert (cycle["data"]["phase"], cycle["data"]["phase_end"]) == ("in arrivo", None)
