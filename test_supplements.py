"""D2-137: supplements with a fake model client and a fake memory store."""

import json
from datetime import date
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from server import create_app
from supplements import DEFAULT_ICON, ICONS, Supplements, icon_messages, measure_name, pick_icon
from test_server import Rig

TODAY = date(2026, 12, 15)


def fake_client(content, calls=None):
    def create(**kwargs):
        if calls is not None:
            calls.append(kwargs)
        message = SimpleNamespace(content=content, tool_calls=None)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)], usage=None)
    return SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))


class FakeMemory:
    """kv and measures like Supabase: one measure per (day, name, source), a second write replaces it."""

    def __init__(self):
        self.kv, self.rows = {}, {}

    def get(self, key):
        return self.kv.get(key)

    def put(self, key, value):
        # The kv column is text, like Supabase's: a list or dict sent as JSON comes back as a string.
        self.kv[key] = value if isinstance(value, str) else json.dumps(value)

    def put_measure(self, day, name, value, source):
        self.rows[(day.isoformat(), name, source)] = float(value)

    def measures(self, since):
        return [{"day": d, "name": n, "value": v, "source": s} for (d, n, s), v in sorted(self.rows.items())
                if d >= since.isoformat()]


# --- the icon -----------------------------------------------------------------------


def test_a_valid_icon_name_is_kept():
    calls = []
    assert pick_icon(fake_client('{"icon": "dumbbell"}', calls), "Creatina") == "dumbbell"
    assert calls[0]["response_format"] == {"type": "json_object"}
    assert calls[0]["messages"][-1]["content"] == "Creatina"


@pytest.mark.parametrize("answer", ['{"icon": "rocket"}', '{"icon": "💊"}', '{"icon": ""}', '{}',
                                    "dumbbell", '{"icon": ["pill"]}', ""])
def test_an_invalid_answer_gets_the_default_icon(answer):
    assert pick_icon(fake_client(answer), "Creatina") == DEFAULT_ICON == "pill"


def test_no_client_or_a_failing_call_gets_the_default_icon():
    assert pick_icon(None, "Creatina") == DEFAULT_ICON

    def broken(**kwargs):
        raise RuntimeError("network down")
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=broken)))
    assert pick_icon(client, "Creatina") == DEFAULT_ICON


def test_the_prompt_lists_every_allowed_icon():
    prompt = icon_messages("Vitamina D")[0]["content"]
    assert all(f"- {icon}:" in prompt for icon in ICONS)


# --- the list -----------------------------------------------------------------------


def test_adding_saves_name_icon_date_and_time_in_kv():
    memory = FakeMemory()
    store = Supplements(memory, fake_client('{"icon": "dumbbell"}'))
    store.add("  Creatina ", TODAY, "08:30")
    assert json.loads(memory.kv["supplements"]) == [{"name": "Creatina", "icon": "dumbbell", "added": "2026-12-15",
                                         "time": "08:30"}]


def test_a_duplicate_name_is_refused_whatever_the_case():
    store = Supplements(FakeMemory())
    store.add("Creatina", TODAY)
    with pytest.raises(ValueError, match="già nella lista"):
        store.add("  CREATINA", TODAY)
    assert [item.name for item in store.items()] == ["Creatina"]


@pytest.mark.parametrize("name", ["", "   "])
def test_an_empty_name_is_refused(name):
    store = Supplements(FakeMemory())
    with pytest.raises(ValueError):
        store.add(name, TODAY)
    assert store.items() == []


def test_a_wrong_time_is_refused():
    with pytest.raises(ValueError, match="HH:MM"):
        Supplements().add("Creatina", TODAY, "25:00")


def test_the_list_survives_a_restart():
    memory = FakeMemory()
    Supplements(memory, fake_client('{"icon": "sun"}')).add("Vitamina D", TODAY)
    restarted = Supplements(memory)  # a new process reading the same kv
    assert [(item.name, item.icon) for item in restarted.items()] == [("Vitamina D", "sun")]


def test_removing_one_and_an_unknown_name():
    store = Supplements(FakeMemory())
    store.add("Creatina", TODAY)
    store.add("Omega 3", TODAY)
    store.remove("creatina")
    assert [item.name for item in store.items()] == ["Omega 3"]
    with pytest.raises(KeyError):
        store.remove("Ferro")


def test_an_unknown_icon_in_kv_reads_as_the_default():
    memory = FakeMemory()
    memory.kv["supplements"] = json.dumps([{"name": "Creatina", "icon": "🏋️", "added": "2026-12-15", "time": None}])
    assert Supplements(memory).items()[0].icon == DEFAULT_ICON


# --- the ticks ----------------------------------------------------------------------


def test_a_tick_is_saved_once_a_day_in_measures():
    memory = FakeMemory()
    store = Supplements(memory)
    store.add("Creatina", TODAY)
    store.tick("Creatina", TODAY)
    store.tick("creatina", TODAY)
    assert memory.rows == {("2026-12-15", "supplement:creatina", "app"): 1.0}
    assert store.status(TODAY)["supplements"][0]["taken"] is True
    assert store.status(date(2026, 12, 16))["supplements"][0]["taken"] is False


def test_untick_sets_the_value_back_to_zero():
    memory = FakeMemory()
    store = Supplements(memory)
    store.add("Creatina", TODAY)
    store.tick("Creatina", TODAY)
    store.tick("Creatina", TODAY, taken=False)
    assert memory.rows == {("2026-12-15", "supplement:creatina", "app"): 0.0}
    assert store.status(TODAY)["supplements"][0]["taken"] is False


def test_ticking_an_unknown_supplement_is_refused():
    memory = FakeMemory()
    with pytest.raises(KeyError):
        Supplements(memory).tick("Creatina", TODAY)
    assert memory.rows == {}


def test_without_a_memory_store_everything_stays_in_this_process():
    store = Supplements()
    store.add("Creatina", TODAY)
    store.tick("Creatina", TODAY)
    store.tick("Creatina", TODAY)
    assert store.local_ticks == {(TODAY, measure_name("Creatina")): 1}
    assert store.status(TODAY)["supplements"][0]["taken"] is True
    store.tick("Creatina", TODAY, taken=False)
    assert store.status(TODAY)["supplements"][0]["taken"] is False


# --- the endpoints ------------------------------------------------------------------


def app_with(tmp_path, memory=None, chat=None):
    rig = Rig(tmp_path)
    return TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, memory=memory))


def test_the_endpoints_add_tick_untick_and_remove(tmp_path):
    memory = FakeMemory()
    http = app_with(tmp_path, memory, fake_client('{"icon": "dumbbell"}'))
    assert http.get("/api/supplements").json()["supplements"] == []
    added = http.post("/api/supplements", json={"name": "Creatina", "time": "08:00"}).json()
    assert added["today"] == "2026-11-10" and added["icons"] == list(ICONS)
    assert added["supplements"] == [{"name": "Creatina", "icon": "dumbbell", "added": "2026-11-10",
                                     "time": "08:00", "taken": False}]
    ticked = http.put("/api/supplements/creatina/tick", json={"taken": True}).json()
    assert ticked["supplements"][0]["taken"] is True
    assert memory.rows == {("2026-11-10", "supplement:creatina", "app"): 1.0}
    assert http.put("/api/supplements/Creatina/tick", json={"taken": False}).json()["supplements"][0]["taken"] is False
    assert http.delete("/api/supplements/Creatina").json()["supplements"] == []


def test_the_endpoints_refuse_a_duplicate_an_empty_name_and_an_unknown_one(tmp_path):
    http = app_with(tmp_path)  # no memory store, no model: in-process list, default icon
    assert http.post("/api/supplements", json={"name": "Creatina"}).json()["supplements"][0]["icon"] == "pill"
    assert http.post("/api/supplements", json={"name": "creatina"}).status_code == 422
    assert http.post("/api/supplements", json={"name": " "}).status_code == 422
    assert http.put("/api/supplements/Ferro/tick", json={"taken": True}).status_code == 404
    assert http.delete("/api/supplements/Ferro").status_code == 404


def test_a_memory_store_failure_is_a_502(tmp_path):
    class Down(FakeMemory):
        def get(self, key):
            raise RuntimeError("memory could not be reached")
    assert app_with(tmp_path, Down()).get("/api/supplements").status_code == 502
