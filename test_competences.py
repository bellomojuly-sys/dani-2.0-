import json

import pytest
from fastapi.testclient import TestClient

import competences
from server import create_app
from test_server import Rig


def area(**changes):
    base = {"id": "python", "name": "Python", "priority": 1, "target": 65,
            "current": None, "measured_on": None, "why": "first requirement",
            "tasks": [{"title": "measure", "done": False}, {"title": "course", "done": False}]}
    return {**base, **changes}


def write(tmp_path, areas):
    path = tmp_path / "competences.json"
    path.write_text(json.dumps({"goal": "interview", "updated": "2026-12-01", "scale": "0-100", "areas": areas}))
    return path


def test_the_real_file_in_the_repository_is_valid():
    real = competences.load()
    assert real.areas[0].id == "python"
    assert all(1 <= a.target <= 100 for a in real.areas)


def test_an_unmeasured_area_stays_null_and_the_focus_asks_to_measure(tmp_path):
    loaded = competences.load(write(tmp_path, [area()]))
    assert loaded.areas[0].current is None  # never shown as 0
    chosen = competences.focus(loaded)
    assert chosen["id"] == "python"
    assert chosen["step"] == "Prima misura il livello di partenza."
    assert chosen["next_task"] == "measure"


def test_focus_skips_reached_areas_and_follows_priority(tmp_path):
    loaded = competences.load(write(tmp_path, [
        area(current=70, measured_on="2026-12-01"),
        area(id="rag", name="RAG", priority=2, target=60, current=20, measured_on="2026-12-01",
             tasks=[{"title": "measure", "done": True}, {"title": "mini rag", "done": False}]),
        area(id="sql", name="SQL", priority=3),
    ]))
    chosen = competences.focus(loaded)
    assert chosen["id"] == "rag"
    assert chosen["step"] == "Sei a 20 su 60: mancano 40 punti."
    assert chosen["next_task"] == "mini rag"


def test_no_focus_when_every_target_is_reached(tmp_path):
    loaded = competences.load(write(tmp_path, [area(current=65, measured_on="2026-12-01")]))
    assert competences.focus(loaded) is None


@pytest.mark.parametrize("bad", [
    [area(target=0)],                                   # a target must be above 0
    [area(target=120)],                                 # and at most 100
    [area(current=-5, measured_on="2026-12-01")],       # a level is 0-100
    [area(current=30)],                                 # a measure without its date
    [area(measured_on="2026-12-01")],                   # a date without a measure
    [area(), area()],                                   # the same id twice
    [area(), area(id="rag")],                           # the same priority twice
    [],                                                 # no areas
    [area(subtopics={"oop": 10})],                      # sub-scores without a measurement
    [area(current=10, measured_on="2026-12-01", subtopics={"oop": 120})],  # a sub-score is 0-100
    [area(current=10, measured_on="2026-12-01", subtopics={"oop": -1})],
    [area(current=10, measured_on="2026-12-01", subtopics={" ": 10})],     # a sub-topic has a name
])
def test_a_broken_map_is_refused(tmp_path, bad):
    with pytest.raises(ValueError):
        competences.load(write(tmp_path, bad))


def test_sub_topic_scores_reach_the_page(tmp_path):
    loaded = competences.load(write(tmp_path, [
        area(current=10, measured_on="2026-12-02", subtopics={"classi_oop": 0, "file_json": 15})]))
    assert loaded.areas[0].subtopics == {"classi_oop": 0, "file_json": 15}  # a 0 stays a 0
    shown = competences.summary(loaded)["areas"][0]["subtopics"]
    assert list(shown) == ["classi_oop", "file_json"]  # the order of the file is kept
    assert competences.summary(competences.load(write(tmp_path, [area()])))["areas"][0]["subtopics"] == {}


def test_an_unreadable_file_is_a_value_error(tmp_path):
    broken = tmp_path / "competences.json"
    broken.write_text("{ not json")
    with pytest.raises(ValueError, match="unreadable"):
        competences.load(broken)
    with pytest.raises(ValueError, match="unreadable"):
        competences.load(tmp_path / "missing.json")


def test_the_endpoint_returns_the_map_with_focus_and_count(tmp_path):
    rig = Rig(tmp_path)
    path = write(tmp_path, [area(), area(id="rag", name="RAG", priority=2, current=10, measured_on="2026-12-01")])
    app = create_app(rig.live, rig.done.append, None, None, "1234", rig.path, web_dir=None, competences_path=path)
    http = TestClient(app)
    assert http.get("/api/competences").status_code == 401  # behind the PIN like every /api route
    body = http.get("/api/competences", headers={"X-Dani-Pin": "1234"}).json()
    assert body["focus"]["id"] == "python"
    assert (body["measured"], body["total"]) == (1, 2)
    assert body["areas"][1]["current"] == 10


def test_the_endpoint_names_a_broken_file(tmp_path):
    rig = Rig(tmp_path)
    path = write(tmp_path, [area(target=0)])
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, competences_path=path)
    answer = TestClient(app).get("/api/competences")
    assert answer.status_code == 500
    assert "competences file invalid" in answer.json()["detail"]
