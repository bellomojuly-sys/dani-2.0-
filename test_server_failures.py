"""D2-130: the server's failure paths that no test reached.

Coverage of server.py showed them: a write to her real calendar that fails
half-way, an "Annulla" that Notion refuses, a Sunday plan that cannot be sent,
a time she gives that Notion does not save. Each test pins what she sees and
that nothing is written twice or lost.
"""

import json
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

from live import Live
from models import AMSTERDAM, Event, Step, Task
from server import BRIEFING_RETRY, create_app
from store import read_settings
from test_server import (NOW, PLAN_OVER_THE_OLD_BLOCK, CalendarRig, FakeTelegram, Rig, _post, _review_rig,
                         _timed_app, at)


# --- a calendar write that fails half-way -------------------------------------------------

def test_a_failed_delete_on_postpone_saves_no_day_and_her_second_yes_finishes(tmp_path):
    from test_chat import ScriptedChat
    study = Task(id="t-study", title="Studio AI · BE-02", status="In Progress", duration_minutes=120)
    chat = ScriptedChat([("Va bene.", [("postpone_task", json.dumps({"tasks": ["t1"], "from_day": "2026-11-12"}))])])
    rig = CalendarRig(tmp_path, chat=chat, tasks=[study])
    rig.calendar.append(Event(calendar="studio", title="Studio AI · BE-02", uid="b", api_id="blk-9",
                              calendar_id="c-s", start=at(10, 15), end=at(10, 17)))
    rig.live.refresh("calendar")
    proposal = rig.http.post("/api/chat", json={"message": "riprogrammalo a giovedì", "history": []}).json()["proposal"]
    rig.fail = RuntimeError("Google answered 500")
    answer = rig.http.post("/api/confirm", json={"id": proposal["id"]})
    assert answer.status_code == 502 and answer.json()["detail"] == "tolti 0 blocchi, poi: Google answered 500"
    assert read_settings(rig.path).postponed == {}  # no day saved while its blocks are still there
    rig.fail = None
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).json()["ok"] is True
    assert rig.deleted == ["blk-9"] and read_settings(rig.path).postponed == {"t-study": date(2026, 11, 12)}


def test_a_failed_delete_of_an_old_block_keeps_the_new_blocks_written_once(tmp_path):
    http, app, _, created, deleted = _review_rig(tmp_path, [("", [("propose_plan", PLAN_OVER_THE_OLD_BLOCK)])],
                                                 g00_closed=True, delete_fails=True)
    plan = http.post("/api/chat", json={"message": "ripianificami la settimana", "history": []}).json()["plan"]
    answer = http.post("/api/confirm", json={"id": plan["id"]})
    assert answer.status_code == 502 and answer.json()["detail"].startswith("blocchi creati; tolti 0 vecchi, poi:")
    http.post("/api/confirm", json={"id": plan["id"]})
    assert created == ["Betsy · G02"] and deleted == []  # the second yes creates nothing again


def test_a_move_whose_calendar_cannot_be_read_again_is_written_but_not_read_back(tmp_path):
    from test_server import _move_call
    rig = CalendarRig(tmp_path, chat=_move_call("e2", "2026-11-12T10:00"))  # e2 = Call con Ruud
    proposal = rig.http.post("/api/chat", json={"message": "sposta la call alle 10"}).json()["proposal"]

    def down(start, end):
        raise RuntimeError("calendar down")

    rig.live.fetch_events = down  # the event is still in what Dani read before
    done = rig.http.post("/api/confirm", json={"id": proposal["id"]}).json()
    assert rig.moved == [("call-1", at(12, 10), at(12, 10, 30))]
    assert done == {"ok": True, "title": "Call con Ruud", "read_back": False}  # never claimed as read back


# --- Annulla that Notion refuses ----------------------------------------------------------

def test_an_annulla_that_notion_refuses_names_the_task(tmp_path):
    from test_chat import ScriptedChat

    def refuse(task_id, status):
        raise RuntimeError("Notion did not confirm")

    rig = Rig(tmp_path)
    chat = ScriptedChat([("", [("mark_done", '{"tasks": ["t1"]}')])])
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                                 set_status=refuse))
    first = http.get("/api/state").json()["tasks"][0]
    body = http.post("/api/chat", json={"message": "fatto", "history": []}).json()
    undone = http.post("/api/undo", json={"id": body["undo"]["id"]}).json()
    assert undone == {"ok": False, "message": f"Non sono riuscita a rimettere: {first['title']}."}


# --- the Sunday plan ----------------------------------------------------------------------

SUNDAY = datetime(2026, 12, 6, 18, 0, tzinfo=AMSTERDAM)


def _sunday_app(tmp_path, tasks, telegram):
    live = Live(lambda: list(tasks), lambda start, end: [], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: SUNDAY)
    live.refresh("all")
    return create_app(live, lambda task_id: None, None, None, None, str(tmp_path / "s.json"), web_dir=None,
                      telegram=telegram, create_block=lambda *a: "id")


def test_a_sunday_plan_that_cannot_be_sent_is_tried_again_after_ten_minutes(tmp_path):
    g02 = Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=180,
               steps=[Step(text="Studio: MCP")])
    tg, down = FakeTelegram(), [True]
    send = tg["send"]

    def flaky(text, buttons=None):
        if down[0] and text.startswith("Il piano della settimana prossima"):
            raise RuntimeError("Telegram down")
        send(text, buttons)

    tg["send"] = flaky
    app = _sunday_app(tmp_path, [g02], tg)

    def plans():
        return sum(text.startswith("Il piano della settimana prossima") for text, _ in tg.sent)

    app.state.tick(SUNDAY)  # fails, never stops the clock
    down[0] = False
    app.state.tick(SUNDAY + BRIEFING_RETRY - timedelta(minutes=1))
    assert plans() == 0  # not before ten minutes
    app.state.tick(SUNDAY + BRIEFING_RETRY)
    assert plans() == 1


def test_a_sunday_without_blocks_to_propose_says_so(tmp_path):
    tg = FakeTelegram()
    _sunday_app(tmp_path, [], tg).state.tick(SUNDAY)
    assert ("Per la settimana prossima non ho blocchi da proporti.", None) in tg.sent


# --- the time she gives on Telegram, when Notion does not save it --------------------------

def test_a_time_notion_does_not_save_is_said_on_the_button_and_in_the_chat(tmp_path):
    tg = FakeTelegram()
    rig, saved, http = _timed_app(tmp_path, [("", [("mark_done", '{"tasks": ["t1"]}')])], telegram=tg, refuse=True)
    first = rig.http.get("/api/state").json()["tasks"][0]
    _post(http, {"message": {"chat": {"id": 42}, "text": "ho chiuso la teoria"}})
    _post(http, {"callback_query": {"id": "q", "data": f"t:{first['id']}:60", "message": {"chat": {"id": 42}}}})
    assert tg.answers[-1] == "Non segnato: Notion did not confirm Actual Time"
    _post(http, {"message": {"chat": {"id": 42}, "text": "2 ore"}})  # the question is still open
    assert tg.sent[-1][0] == "Non segnato: Notion did not confirm Actual Time" and saved == []


# --- Fitbit in the chat -------------------------------------------------------------------

def test_a_fitbit_failure_leaves_the_chat_working_without_a_body_line(tmp_path):
    from test_server import FakeChat

    class Broken:
        def read_day(self, day):
            raise RuntimeError("Fitbit is not connected yet")

    rig, chat = Rig(tmp_path), FakeChat("ok")
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, fitbit=Broken()))
    assert http.post("/api/chat", json={"message": "ciao", "history": []}).json()["reply"] == "ok"
    assert "Fitbit" not in chat.seen["messages"][0]["content"]
