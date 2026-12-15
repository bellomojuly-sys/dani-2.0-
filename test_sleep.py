"""D2-134: last night's sleep, saved with the day's cycle phase."""

from datetime import date

import pytest
from fastapi.testclient import TestClient

from server import create_app
from sleep import HOURS_NAME, PHASE_NAME, SOURCE, Sleep
from test_server import Rig
from test_supplements import FakeMemory

TODAY = date(2026, 12, 15)


def test_a_valid_value_is_saved_with_the_day_and_the_phase():
    memory = FakeMemory()
    answer = Sleep(memory).save(TODAY, 7.5, "luteale")
    assert memory.rows == {("2026-12-15", HOURS_NAME, SOURCE): 7.5, ("2026-12-15", PHASE_NAME, SOURCE): 4.0}
    assert answer == {"today": "2026-12-15", "hours": 7.5, "phase": "luteale"}


def test_without_a_cycle_only_the_hours_are_saved():
    memory = FakeMemory()
    assert Sleep(memory).save(TODAY, 6, None)["phase"] is None
    assert list(memory.rows) == [("2026-12-15", HOURS_NAME, SOURCE)]


@pytest.mark.parametrize("hours", [-0.5, 16.5, None, "tanto", True])
def test_out_of_range_or_not_a_number_is_refused(hours):
    memory = FakeMemory()
    with pytest.raises(ValueError):
        Sleep(memory).save(TODAY, hours, "luteale")
    assert memory.rows == {}


def test_the_limits_0_and_16_are_accepted():
    sleep = Sleep()
    assert sleep.save(TODAY, 0)["hours"] == 0
    assert sleep.save(TODAY, 16)["hours"] == 16


def test_saving_twice_keeps_one_value():
    memory = FakeMemory()
    sleep = Sleep(memory)
    sleep.save(TODAY, 5, "luteale")
    sleep.save(TODAY, 8, "luteale")
    assert [key for key in memory.rows if key[1] == HOURS_NAME] == [("2026-12-15", HOURS_NAME, SOURCE)]
    assert sleep.status(TODAY)["hours"] == 8


def test_fitbit_and_other_days_are_not_read_as_today():
    memory = FakeMemory()
    memory.put_measure(TODAY, HOURS_NAME, 4, "fitbit")
    memory.put_measure(date(2026, 12, 16), HOURS_NAME, 9, SOURCE)
    assert Sleep(memory).status(TODAY) == {"today": "2026-12-15", "hours": None, "phase": None}


def app_with(tmp_path, memory):
    rig = Rig(tmp_path)
    return TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))


def test_the_endpoints_save_with_the_cycle_phase_and_refuse_a_wrong_value(tmp_path):
    memory = FakeMemory()
    http = app_with(tmp_path, memory)
    assert http.get("/api/sleep").json() == {"today": "2026-11-10", "hours": None, "phase": None}
    http.put("/api/settings", json={"cycle": {"start": "2026-11-08", "cycle_length": 28, "period_length": 5}})
    saved = http.put("/api/sleep", json={"hours": 7}).json()
    assert saved == {"today": "2026-11-10", "hours": 7, "phase": "in arrivo"}  # start not confirmed
    assert http.put("/api/sleep", json={"hours": 20}).status_code == 422
    assert http.get("/api/sleep").json()["hours"] == 7


def test_a_failed_supabase_write_is_shown(tmp_path):
    class Down(FakeMemory):
        def put_measure(self, day, name, value, source):
            raise RuntimeError("memory could not be reached")
    answer = app_with(tmp_path, Down()).put("/api/sleep", json={"hours": 7})
    assert answer.status_code == 502 and "could not be reached" in answer.json()["detail"]
