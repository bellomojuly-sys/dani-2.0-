"""Every endpoint with fake sources, a fake Notion write and fake models."""

import json
import pathlib
from datetime import date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from ical_client import read_calendars
from live import Live
from models import AMSTERDAM
from notion_client import task_from_page
from server import create_app
from store import UserSettings, read_settings, write_settings
from test_chat import FakeChat, FakeWhisper

with open("fixtures/notion_query.json") as handle:
    TASKS = [task_from_page(page) for page in json.load(handle)["results"]]
with open("fixtures/calendar.ics", "rb") as handle:
    ICS = handle.read()

NOW = datetime(2026, 11, 10, 13, 21, 5, tzinfo=AMSTERDAM)


class Rig:
    """One app with its fakes, so a test can look at what was written."""

    def __init__(self, tmp_path, chat=None, voice=None, pin=None, mark_done=None, prioritize=None):
        self.done = []
        self.path = str(tmp_path / "settings.json")
        self.live = Live(
            lambda: list(TASKS),
            lambda start, end: read_calendars(["fixture"], start, end, fetch=lambda url: ICS),
            prioritize or (lambda tasks, today, context: {"ok": False, "reason": "no model in tests", "priority": None}),
            clock=lambda: NOW,
        )
        self.live.refresh("all")
        app = create_app(self.live, mark_done or self.done.append, chat, voice, pin, self.path, web_dir=None)
        self.http = TestClient(app)

    def event(self, title):
        return next(e for e in self.http.get("/api/state").json()["events"] if e["title"] == title)


@pytest.fixture
def rig(tmp_path):
    return Rig(tmp_path)


def test_state_has_tasks_events_sources_and_chat_flags(rig):
    state = rig.http.get("/api/state").json()
    assert len(state["tasks"]) == 3 and state["sources"]["notion"]["ok"] is True
    assert state["hidden_events"] == []
    assert state["chat"] == {"text": False, "whisper": False}


def test_ticking_a_task_marks_it_done_in_notion_and_removes_it(rig):
    answer = rig.http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id})
    assert answer.status_code == 200 and answer.json()["notion"] == "done"
    assert rig.done == [TASKS[0].id]
    assert TASKS[0].id not in [task["id"] for task in rig.http.get("/api/state").json()["tasks"]]


def test_ticking_an_unknown_task_writes_nothing(rig):
    assert rig.http.post("/api/tick", json={"kind": "task", "id": "invented"}).status_code == 404
    assert rig.done == []


def test_a_failed_notion_write_is_reported_and_the_task_stays(tmp_path):
    def refuse(task_id):
        raise RuntimeError("Notion answered HTTP 403: no update capability")

    rig = Rig(tmp_path, mark_done=refuse)
    answer = rig.http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id})
    assert answer.status_code == 502 and "403" in answer.json()["detail"]
    assert len(rig.http.get("/api/state").json()["tasks"]) == 3


def test_ticking_an_event_hides_it_and_remembers_it_on_disk(rig):
    rig.http.put("/api/settings", json={"tickable_calendars": ["studio"]})
    call = rig.event("Call con Ruud")
    answer = rig.http.post("/api/tick", json={"kind": "event", "id": call["key"]})
    assert answer.status_code == 200 and "pending" in answer.json()["calendar"]
    state = rig.http.get("/api/state").json()
    assert "Call con Ruud" not in [event["title"] for event in state["events"]]
    assert [entry["title"] for entry in state["hidden_events"]] == ["Call con Ruud"]
    assert read_settings(rig.path).hidden_events[0].key == call["key"]  # survives a restart
    assert rig.done == []  # an event never touches Notion


def test_an_event_of_a_fixed_calendar_cannot_be_ticked(rig):
    rig.http.put("/api/settings", json={"tickable_calendars": ["personale"]})
    call = rig.event("Call con Ruud")
    answer = rig.http.post("/api/tick", json={"kind": "event", "id": call["key"]})
    assert answer.status_code == 403
    assert read_settings(rig.path).hidden_events == []


def test_unknown_event_and_wrong_kind_are_refused(rig):
    assert rig.http.post("/api/tick", json={"kind": "event", "id": "nope"}).status_code == 404
    assert rig.http.post("/api/tick", json={"kind": "email", "id": "x"}).status_code == 422


def test_unhide_brings_the_event_back(rig):
    rig.http.put("/api/settings", json={"tickable_calendars": ["studio"]})
    key = rig.event("Call con Ruud")["key"]
    rig.http.post("/api/tick", json={"kind": "event", "id": key})
    assert rig.http.post("/api/unhide", json={"key": key}).status_code == 200
    assert rig.event("Call con Ruud")["key"] == key


def test_settings_are_saved_and_keep_the_hidden_events(rig):
    rig.http.put("/api/settings", json={"tickable_calendars": ["studio"]})
    rig.http.post("/api/tick", json={"kind": "event", "id": rig.event("Call con Ruud")["key"]})
    body = {"context": "Max 7 ore al giorno", "tickable_calendars": ["studio", " personale ", ""],
            "cycle": {"start": "2026-11-08", "cycle_length": 30, "period_length": 4}}
    saved = rig.http.put("/api/settings", json=body).json()
    assert saved["context"] == "Max 7 ore al giorno"
    assert saved["tickable_calendars"] == ["studio", "personale"]
    assert len(saved["hidden_events"]) == 1  # the page cannot erase them by saving
    assert saved.pop("priority_recalculated") is True
    assert saved.pop("stored") == "server"  # no Supabase in this rig: she is told it is lost at a restart
    assert rig.http.get("/api/settings").json() == saved
    assert rig.http.get("/api/state").json()["cycle"]["phase"] == "in arrivo"


def test_saving_a_new_context_reasks_the_priority_at_once(tmp_path):
    asked = []

    def prioritize(tasks, today, context):
        asked.append(context)
        rows = [{"id": task.id, "reason": "test"} for task in tasks]
        return {"ok": True, "reason": "verified", "priority": rows}

    rig = Rig(tmp_path, prioritize=prioritize)
    answer = rig.http.put("/api/settings", json={"context": "Prima gli esami"}).json()
    assert answer["priority_recalculated"] is True
    assert asked == ["Prima gli esami"]  # the model saw the new context, now
    assert rig.http.get("/api/state").json()["priority"]["ok"] is True


def test_saving_the_same_context_twice_asks_the_model_once(tmp_path):
    asked = []

    def prioritize(tasks, today, context):
        asked.append(context)
        return {"ok": True, "reason": "verified",
                "priority": [{"id": task.id, "reason": "test"} for task in tasks]}

    rig = Rig(tmp_path, prioritize=prioritize)
    rig.http.put("/api/settings", json={"context": "Prima gli esami"})
    rig.http.put("/api/settings", json={"context": "Prima gli esami"})
    assert asked == ["Prima gli esami"]  # update_priority skipped the second call


def test_a_priority_failure_does_not_lose_the_save(tmp_path):
    def refuse(tasks, today, context):
        raise RuntimeError("model down")

    rig = Rig(tmp_path, prioritize=refuse)
    answer = rig.http.put("/api/settings", json={"context": "Prima gli esami"})
    assert answer.status_code == 200
    assert answer.json()["priority_recalculated"] is False
    assert read_settings(rig.path).context == "Prima gli esami"  # saved on disk anyway


def test_invalid_settings_are_refused_and_nothing_is_saved(rig):
    answer = rig.http.put("/api/settings", json={"cycle": {"start": "2026-11-08", "cycle_length": 3}})
    assert answer.status_code == 422
    assert rig.http.get("/api/settings").json()["cycle"] is None


def test_started_today_confirms_the_cycle_and_keeps_the_lengths(rig):
    rig.http.put("/api/settings", json={"cycle": {"start": "2026-11-08", "cycle_length": 30, "period_length": 4}})
    cycle = rig.http.post("/api/cycle/started").json()
    assert cycle == {"start": "2026-11-10", "cycle_length": 30, "period_length": 4, "confirmed": True}
    state = rig.http.get("/api/state").json()["cycle"]
    assert (state["phase"], state["day"], state["estimated"]) == ("mestruale", 1, False)


def test_the_health_page_reads_the_saved_cycle_and_waits_for_the_rest(rig):
    # D2-142: no cycle yet → every section is a placeholder; after "È iniziato oggi" the cycle section has data.
    sections = rig.http.get("/api/health").json()["sections"]
    assert [s["key"] for s in sections][:4] == ["sonno", "energia", "integratori", "ciclo"]
    assert all(s["data"] is None and s["placeholder"] for s in sections)
    rig.http.post("/api/cycle/started")
    cycle = next(s for s in rig.http.get("/api/health").json()["sections"] if s["key"] == "ciclo")
    assert (cycle["data"]["phase"], cycle["data"]["phase_start"], cycle["placeholder"]) == ("mestruale", "2026-11-10", None)


def test_a_saved_card_value_reaches_the_salute_charts(rig):
    # D2-139: what she saves on an Oggi card (sleep, a supplement tick) is in the Salute series the same day.
    assert rig.http.put("/api/sleep", json={"hours": 6.5}).status_code == 200
    rig.http.post("/api/supplements", json={"name": "Creatina"})
    rig.http.put("/api/supplements/Creatina/tick", json={"taken": True})
    series = rig.http.get("/api/health/series").json()
    assert (series["start"], series["end"]) == ("2026-11-09", "2026-11-15")
    today = next(d for d in series["days"] if d["day"] == "2026-11-10")
    assert (today["sleep"], today["supplements"]) == (6.5, 1)
    assert series["summary"]["supplements"] == [{"name": "Creatina", "days": 1}]
    month = rig.http.get("/api/health/series", params={"period": "month"}).json()
    assert (month["start"], month["end"], len(month["days"])) == ("2026-11-01", "2026-11-30", 30)


def test_a_wrong_salute_period_is_refused(rig):
    assert rig.http.get("/api/health/series", params={"period": "year"}).status_code == 422
    answer = rig.http.get("/api/health/series", params={"period": "custom", "start": "2026-11-10", "end": "2026-11-01"})
    assert answer.status_code == 422


def test_started_today_works_without_previous_cycle_settings(rig):
    assert rig.http.post("/api/cycle/started").json()["cycle_length"] == 28


def test_refresh_rereads_a_source_and_gmail_is_not_connected(rig):
    assert rig.http.post("/api/refresh", json={"source": "notion"}).json()["sources"]["notion"]["ok"] is True
    assert rig.http.post("/api/refresh", json={"source": "gmail"}).status_code == 409
    assert rig.http.post("/api/refresh", json={"source": "bevel"}).status_code == 422


def test_chat_answers_with_context_and_data_in_the_prompt(tmp_path):
    chat = FakeChat("Oggi hai la lezione alle 9.")
    rig = Rig(tmp_path, chat=chat)
    rig.http.put("/api/settings", json={"context": "Niente studio la domenica"})
    answer = rig.http.post("/api/chat", json={"message": "Cosa ho oggi?", "history": []})
    assert answer.json() == {"reply": "Oggi hai la lezione alle 9."}
    system = chat.seen["messages"][0]["content"]
    assert "Niente studio la domenica" in system and "Lezione MA-AAI" in system
    assert rig.done == []  # the chat never writes


def test_chat_refusals(tmp_path, rig):
    assert rig.http.post("/api/chat", json={"message": "ciao"}).status_code == 503  # no key
    with_model = Rig(tmp_path, chat=FakeChat(""))
    assert with_model.http.post("/api/chat", json={"message": "ciao"}).status_code == 502  # empty answer
    assert with_model.http.post("/api/chat", json={"message": ""}).status_code == 422


def test_transcribe_returns_text_and_refuses_when_not_set_up(tmp_path, rig):
    assert rig.http.post("/api/transcribe", content=b"audio").status_code == 503
    voice = FakeWhisper("sposta la call")
    with_voice = Rig(tmp_path, voice=voice)
    answer = with_voice.http.post("/api/transcribe", content=b"audio", headers={"content-type": "audio/mp4"})
    assert answer.json() == {"text": "sposta la call"}
    assert voice.seen["file"] == ("voice.m4a", b"audio")
    with_voice.http.post("/api/transcribe", content=b"audio", headers={"content-type": "audio/webm"})
    assert voice.seen["file"] == ("voice.webm", b"audio")
    assert with_voice.http.post("/api/transcribe", content=b"").status_code == 422


def test_with_a_pin_every_api_call_needs_it(tmp_path):
    rig = Rig(tmp_path, pin="4821")
    assert rig.http.get("/api/state").status_code == 401
    assert rig.http.get("/api/state", headers={"X-Dani-Pin": "0000"}).status_code == 401
    assert rig.http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id}).status_code == 401
    assert rig.done == []
    assert rig.http.get("/api/state", headers={"X-Dani-Pin": "4821"}).status_code == 200


# --- Google Calendar connected in writing ------------------------------------------

from models import Event, Task  # noqa: E402
from test_chat import FakeToolChat  # noqa: E402


def at(day, hour, minute=0):
    return datetime(2026, 11, day, hour, minute, tzinfo=AMSTERDAM)


class CalendarRig:
    """An app whose events come "from the API" (they have ids) and whose
    calendar writes are recorded and applied to an in-memory calendar."""

    def __init__(self, tmp_path, chat=None, fail=None, tasks=None):
        self.calendar = [
            Event(calendar="personale", title="Palestra", uid="gym", api_id="gym-1", calendar_id="c-p", start=at(11, 7, 30), end=at(11, 9)),
            Event(calendar="studio", title="Call con Ruud", uid="call", api_id="call-1", calendar_id="c-s", start=at(12, 15), end=at(12, 15, 30)),
            Event(calendar="lavoro", title="Turno ristorante", uid="shift", api_id="shift-1", calendar_id="c-l", start=at(12, 17), end=at(12, 23)),
            Event(calendar="studio", title="Blocco iCal", uid="ical", start=at(13, 10), end=at(13, 11)),  # no api_id
        ]
        self.tasks = list(tasks or [])
        self.deleted, self.moved, self.created, self.created_tasks, self.fail = [], [], [], [], fail
        self.descriptions = []
        self.path = str(tmp_path / "settings.json")
        self.live = Live(lambda: list(self.tasks), lambda start, end: list(self.calendar),
                         lambda tasks, today, context: {"ok": False, "reason": "none", "priority": None}, clock=lambda: NOW)
        self.live.refresh("all")
        app = create_app(self.live, lambda task_id: None, chat, None, None, self.path, web_dir=None,
                         delete_event=self._delete, move_event=self._move, create_block=self._create,
                         create_task=self._create_task)
        self.http = TestClient(app)

    def _delete(self, event):
        if self.fail:
            raise self.fail
        self.deleted.append(event.api_id)
        self.calendar = [e for e in self.calendar if e.api_id != event.api_id]

    def _move(self, event, start, end):
        if self.fail:
            raise self.fail
        self.moved.append((event.api_id, start, end))
        self.calendar = [e.model_copy(update={"start": start, "end": end}) if e.api_id == event.api_id else e for e in self.calendar]

    def _create(self, title, start, end, description=""):
        if self.fail:
            raise self.fail
        self.descriptions.append(description)
        api_id = f"blk-{len(self.created) + 1}"
        self.created.append((title, start, end))
        self.calendar.append(Event(calendar="studio", title=title, uid=api_id, api_id=api_id, calendar_id="c-s", start=start, end=end))
        return api_id

    def _create_task(self, title, area, deadline, duration_minutes):
        if self.fail:
            raise self.fail
        made = Task(id=f"nt-{len(self.created_tasks) + 1}", title=title, area=area,
                    status="Not Started", deadline=deadline, duration_minutes=duration_minutes)
        self.created_tasks.append(made)
        self.tasks.append(made)
        return made

    def key(self, title):
        return next(e.key for e in self.calendar if e.title == title)


def test_ticking_an_api_event_deletes_it_from_the_calendar(tmp_path):
    rig = CalendarRig(tmp_path)
    answer = rig.http.post("/api/tick", json={"kind": "event", "id": rig.key("Palestra")})
    assert answer.json()["calendar"] == "deleted" and rig.deleted == ["gym-1"]
    state = rig.http.get("/api/state").json()
    assert "Palestra" not in [e["title"] for e in state["events"]] and state["hidden_events"] == []
    assert state["calendar_write"] == {"delete": True, "move": True, "create_block": True}


def test_a_fixed_calendar_is_never_deleted_and_an_ical_event_is_only_hidden(tmp_path):
    rig = CalendarRig(tmp_path)
    assert rig.http.post("/api/tick", json={"kind": "event", "id": rig.key("Turno ristorante")}).status_code == 403
    answer = rig.http.post("/api/tick", json={"kind": "event", "id": rig.key("Blocco iCal")})
    assert "pending" in answer.json()["calendar"]
    assert rig.deleted == []


def test_a_refused_delete_is_reported_and_the_event_stays(tmp_path):
    rig = CalendarRig(tmp_path, fail=RuntimeError("Google Calendar answered HTTP 403: need writer access"))
    answer = rig.http.post("/api/tick", json={"kind": "event", "id": rig.key("Palestra")})
    assert answer.status_code == 502 and "403" in answer.json()["detail"]
    assert "Palestra" in [e["title"] for e in rig.http.get("/api/state").json()["events"]]


def _move_call(event, new_start):
    return FakeToolChat("", [("propose_move", json.dumps({"event": event, "new_start": new_start}))])


def test_a_proposal_changes_nothing_until_confirmed_and_confirming_twice_changes_nothing_more(tmp_path):
    rig = CalendarRig(tmp_path, chat=_move_call("e2", "2026-11-12T10:00"))  # e2 = Call con Ruud
    answer = rig.http.post("/api/chat", json={"message": "sposta la call alle 10"}).json()
    proposal = answer["proposal"]
    assert "Propongo di spostare «Call con Ruud»" in answer["reply"] and answer["reply"].endswith("Confermi?")
    assert proposal["new_start"] == "2026-11-12T10:00:00+01:00" and proposal["warnings"] == []
    assert rig.moved == []  # the calendar is unchanged after a proposal

    done = rig.http.post("/api/confirm", json={"id": proposal["id"]})
    assert done.json() == {"ok": True, "title": "Call con Ruud", "read_back": True}
    assert rig.moved == [("call-1", at(12, 10), at(12, 10, 30))]
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 404
    assert len(rig.moved) == 1


def test_a_proposal_onto_a_shift_carries_the_warning(tmp_path):
    rig = CalendarRig(tmp_path, chat=_move_call("e2", "2026-11-12T17:00"))
    answer = rig.http.post("/api/chat", json={"message": "sposta la call alle 17"}).json()
    assert answer["proposal"]["warnings"] == ["si sovrappone a «Turno ristorante» (17:00–23:00, lavoro)"]


def test_a_move_the_code_refuses_gives_a_reply_and_no_proposal(tmp_path):
    rig = CalendarRig(tmp_path, chat=_move_call("e3", "2026-11-13T17:00"))  # e3 = the shift
    answer = rig.http.post("/api/chat", json={"message": "sposta il turno"}).json()
    assert "proposal" not in answer and "impegno fisso" in answer["reply"]


def test_rejecting_removes_the_proposal(tmp_path):
    rig = CalendarRig(tmp_path, chat=_move_call("e2", "2026-11-12T10:00"))
    proposal = rig.http.post("/api/chat", json={"message": "sposta"}).json()["proposal"]
    assert rig.http.post("/api/reject", json={"id": proposal["id"]}).json() == {"ok": True}
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 404
    assert rig.moved == []


def test_confirm_refuses_when_the_event_changed_or_the_write_fails(tmp_path):
    rig = CalendarRig(tmp_path, chat=_move_call("e2", "2026-11-12T10:00"))
    proposal = rig.http.post("/api/chat", json={"message": "sposta"}).json()["proposal"]
    rig.calendar = [e.model_copy(update={"start": at(12, 14), "end": at(12, 14, 30)}) if e.uid == "call" else e for e in rig.calendar]
    rig.live.refresh("calendar")  # she moved it by hand in the meantime
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 409
    assert rig.moved == []

    failing = CalendarRig(tmp_path, chat=_move_call("e2", "2026-11-12T10:00"))
    proposal = failing.http.post("/api/chat", json={"message": "sposta"}).json()["proposal"]
    failing.fail = RuntimeError("Google Calendar answered HTTP 403: need writer access")
    assert failing.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 502
    failing.fail = None  # the proposal is still there: she can confirm again once it is fixed
    assert failing.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 200


def test_an_ical_event_cannot_be_moved(tmp_path):
    rig = CalendarRig(tmp_path, chat=_move_call("e4", "2026-11-13T12:00"))  # e4 = Blocco iCal
    proposal = rig.http.post("/api/chat", json={"message": "sposta"}).json()["proposal"]
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 409
    assert rig.moved == []


def test_without_calendar_write_the_chat_only_talks_and_confirm_is_refused(tmp_path):
    chat = FakeChat("Non posso ancora spostarlo.")
    rig = Rig(tmp_path, chat=chat)
    assert rig.http.post("/api/chat", json={"message": "sposta la call"}).json() == {"reply": "Non posso ancora spostarlo."}
    assert "not connected yet" in chat.seen["messages"][0]["content"]
    assert rig.http.post("/api/confirm", json={"id": "x"}).status_code == 404
    assert rig.http.get("/api/state").json()["calendar_write"] == {"delete": False, "move": False, "create_block": False}


# --- study blocks: accept, move, reject (D2-052, D2-053) ----------------------

from models import Task  # noqa: E402

STUDY_TASK = Task(id="t-study", title="Studio AI", status="In Progress", duration_minutes=60)


def test_accepting_a_block_changes_nothing_until_confirmed_and_confirming_twice_adds_nothing(tmp_path):
    rig = CalendarRig(tmp_path, tasks=[STUDY_TASK])
    answer = rig.http.post("/api/block", json={"task_id": "t-study", "start": "2026-11-12T10:00"}).json()
    assert "Propongo di creare il blocco di studio «Studio AI»" in answer["reply"]
    assert answer["proposal"]["warnings"] == []
    assert rig.created == []  # the calendar is unchanged after a proposal

    done = rig.http.post("/api/confirm", json={"id": answer["proposal"]["id"]})
    assert done.json() == {"ok": True, "title": "Studio AI", "read_back": True}
    assert rig.created == [("Studio AI", at(12, 10), at(12, 11))]
    assert rig.descriptions == [""]  # no code, no step, no goal: no description (D2-119)
    assert rig.http.post("/api/confirm", json={"id": answer["proposal"]["id"]}).status_code == 404
    assert len(rig.created) == 1


def test_a_block_of_a_sub_phase_carries_its_id_step_and_definition_of_done(tmp_path):
    """D2-119, her planner rules: the block in the study calendar has the
    roadmap ID and the definition of done in its description."""
    from models import Step
    g02 = Task(id="g02", title="Betsy · G02 MCP + RAG", status="Not Started", duration_minutes=720,
               steps=[Step(text="Build: piccolo server MCP")], goal="un server MCP con due tool, test verdi")
    rig = CalendarRig(tmp_path, tasks=[g02])
    asked = {"task_id": "g02", "start": "2026-11-12T10:00", "end": "2026-11-12T11:12", "step": "Build: piccolo server MCP"}
    proposal = rig.http.post("/api/block", json=asked).json()["proposal"]
    assert proposal["title"] == "Betsy · G02 MCP + RAG — Build: piccolo server MCP"
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 200
    assert rig.descriptions == ["ID: G02\nFase: Build: piccolo server MCP\nFatto quando: un server MCP con due tool, test verdi"]
    unknown = rig.http.post("/api/block", json={**asked, "step": "Studio: altro"})
    assert unknown.status_code == 422 and "non ha la fase" in unknown.json()["detail"]


def test_a_block_moved_onto_a_shift_is_flagged_before_her_yes(tmp_path):
    rig = CalendarRig(tmp_path, tasks=[STUDY_TASK])
    answer = rig.http.post("/api/block", json={"task_id": "t-study", "start": "2026-11-12T16:30"}).json()
    assert answer["proposal"]["warnings"] == ["si sovrappone a «Turno ristorante» (17:00–23:00, lavoro)"]
    assert rig.created == []


def test_block_requests_the_code_refuses_and_without_calendar_write(tmp_path):
    rig = CalendarRig(tmp_path, tasks=[STUDY_TASK])
    assert rig.http.post("/api/block", json={"task_id": "ghost", "start": "2026-11-12T10:00"}).status_code == 422
    read_only = Rig(tmp_path)  # no create_block wired
    answer = read_only.http.post("/api/block", json={"task_id": TASKS[0].id, "start": "2026-11-12T10:00"})
    assert answer.status_code == 503
    assert rig.created == [] and read_only.done == []


def test_confirm_refuses_a_block_whose_task_was_closed_in_the_meantime(tmp_path):
    rig = CalendarRig(tmp_path, tasks=[STUDY_TASK])
    proposal = rig.http.post("/api/block", json={"task_id": "t-study", "start": "2026-11-12T10:00"}).json()["proposal"]
    rig.tasks = []
    rig.live.refresh("notion")  # the task was done (or removed) after the proposal
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 409
    assert rig.created == []


def test_a_failed_calendar_write_keeps_the_block_proposal(tmp_path):
    rig = CalendarRig(tmp_path, tasks=[STUDY_TASK])
    proposal = rig.http.post("/api/block", json={"task_id": "t-study", "start": "2026-11-12T10:00"}).json()["proposal"]
    rig.fail = RuntimeError("Google Calendar answered HTTP 403: need writer access")
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 502
    rig.fail = None  # she can confirm again once it is fixed
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 200


def test_a_rejected_block_is_not_proposed_again_and_restore_undoes_it(rig):
    blocks = rig.http.get("/api/state").json()["blocks"]
    rejected_id = blocks[0]["task_id"]
    assert rig.http.post("/api/block/reject", json={"task_id": rejected_id}).json() == {"ok": True}
    state = rig.http.get("/api/state").json()
    assert rejected_id not in {block["task_id"] for block in state["blocks"]}
    assert read_settings(rig.path).rejected_blocks == [rejected_id]  # survives a restart
    rig.http.post("/api/block/restore", json={"task_id": rejected_id})
    assert rejected_id in {block["task_id"] for block in rig.http.get("/api/state").json()["blocks"]}


# --- a new Notion task from the chat (D2-055) ------------------------------------


def _task_call(arguments):
    return FakeToolChat("", [("propose_task", json.dumps(arguments))])


def test_a_task_proposal_writes_nothing_until_confirmed_then_creates_and_reads_back(tmp_path):
    existing = Task(id="t-1", title="Studiare F6", area="University", status="Not Started")
    rig = CalendarRig(tmp_path, tasks=[existing],
                      chat=_task_call({"title": "comprare le lenti", "area": "university", "deadline": "2026-11-20"}))
    answer = rig.http.post("/api/chat", json={"message": "nuovo task: comprare le lenti"}).json()
    proposal = answer["proposal"]
    assert answer["reply"].startswith("Propongo di creare il task «comprare le lenti»")
    assert answer["reply"].endswith("Confermi?")
    assert proposal["kind"] == "task" and proposal["area"] == "University"
    assert rig.created_tasks == []  # Notion is unchanged after a proposal

    done = rig.http.post("/api/confirm", json={"id": proposal["id"]})
    assert done.json() == {"ok": True, "title": "comprare le lenti", "read_back": True}
    assert [made.title for made in rig.created_tasks] == ["comprare le lenti"]
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 404
    assert len(rig.created_tasks) == 1  # confirming twice changes nothing more


def test_an_unknown_area_is_refused_in_the_chat_and_nothing_is_proposed(tmp_path):
    rig = CalendarRig(tmp_path, chat=_task_call({"title": "x", "area": "Zumba"}))
    answer = rig.http.post("/api/chat", json={"message": "nuovo task: x"}).json()
    assert "Non posso proporre questo task" in answer["reply"] and "proposal" not in answer
    assert rig.created_tasks == []


def test_a_failed_notion_create_is_reported_and_the_proposal_survives(tmp_path):
    rig = CalendarRig(tmp_path, chat=_task_call({"title": "pagare DUO"}))
    proposal = rig.http.post("/api/chat", json={"message": "nuovo task: pagare DUO"}).json()["proposal"]
    rig.fail = RuntimeError("Notion answered HTTP 502: boom")
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 502
    assert rig.created_tasks == []
    rig.fail = None  # she can confirm again once it is fixed
    assert rig.http.post("/api/confirm", json={"id": proposal["id"]}).status_code == 200


# --- D2-056: the chat reads by itself and says what it read ----------------------


def test_chat_with_read_tools_returns_the_answer_and_what_was_read(tmp_path):
    from reader import build_read_tools
    from test_chat import ScriptedChat

    rig = Rig(tmp_path)
    chat = ScriptedChat([("", [("read_tasks", '{"area": "University"}')]), ("Hai tre task.", [])])
    tools = build_read_tools(lambda start, end: [], lambda: list(rig.live.tasks))
    app = create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, read_tools=tools)
    answer = TestClient(app).post("/api/chat", json={"message": "cosa devo fare per l'università?", "history": []})
    assert answer.status_code == 200
    assert answer.json() == {"reply": "Hai tre task.", "reads": [{"tool": "read_tasks", "arguments": {"area": "University"}}]}
    assert rig.done == []  # reading never writes


# --- D2-057: token monitoring ----------------------------------------------------


def test_usage_endpoint_reports_totals_or_says_it_is_off(tmp_path):
    from types import SimpleNamespace

    from usage import UsageLog

    rig = Rig(tmp_path)
    assert rig.http.get("/api/usage").json() == {"enabled": False}
    log = UsageLog(lambda: NOW.date())
    log.record("deepseek-flash", "chat", SimpleNamespace(prompt_tokens=900, completion_tokens=80))
    app = create_app(rig.live, rig.done.append, None, None, "1234", rig.path, web_dir=None, usage_log=log)
    http = TestClient(app)
    assert http.get("/api/usage").status_code == 401  # behind the PIN like every /api route
    body = http.get("/api/usage", headers={"X-Dani-Pin": "1234"}).json()
    assert body["enabled"] is True and body["today"] == {"input": 900, "output": 80, "calls": 1}


def test_state_says_which_commit_is_live(rig, monkeypatch):
    assert rig.http.get("/api/state").json()["version"] == "locale"
    monkeypatch.setenv("RENDER_GIT_COMMIT", "0fba9fa1234567")
    assert rig.http.get("/api/state").json()["version"] == "0fba9fa"


def test_the_page_and_its_code_are_never_served_from_an_old_cache(tmp_path):
    web = tmp_path / "web"
    web.mkdir()
    (web / "index.html").write_text("<html></html>")
    (web / "app.js").write_text("// code")
    rig = Rig(tmp_path)
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=str(web))
    http = TestClient(app)
    assert http.get("/").headers["cache-control"] == "no-cache"
    assert http.get("/app.js").headers["cache-control"] == "no-cache"
    assert "cache-control" not in http.get("/api/state").headers


def test_the_service_worker_is_served_at_the_root_and_keeps_only_the_page_files(tmp_path):
    """The app opens from the phone's copy (sw.js): it is served at / (its scope),
    checked again on every open, and its copy lists only files that exist in
    web/ — never /api, where her data and the PIN go."""
    import re
    web = pathlib.Path(__file__).parent / "web"
    rig = Rig(tmp_path)
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=str(web))
    http = TestClient(app)
    answer = http.get("/sw.js")
    assert answer.status_code == 200
    assert answer.headers["cache-control"] == "no-cache"
    shell = re.search(r"const SHELL = \[(.*?)\];", answer.text).group(1)
    paths = re.findall(r'"([^"]+)"', shell)
    assert "/" in paths and "/app.js" in paths
    for path in paths:
        assert not path.startswith("/api")
        assert path == "/" or (web / path.lstrip("/")).is_file(), path


def test_the_life_page_goes_into_the_chat_prompt_and_its_status_into_the_state(tmp_path):
    from context import LifeContext

    rig = Rig(tmp_path)
    life = LifeContext(lambda: "Domenica niente studio. Obiettivo: lavoro entro dicembre.")
    life.refresh()
    chat = FakeChat("Va bene.")
    app = create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, life=life)
    http = TestClient(app)
    assert http.post("/api/chat", json={"message": "pianifica", "history": []}).status_code == 200
    assert "lavoro entro dicembre" in chat.seen["messages"][0]["content"]
    assert http.get("/api/state").json()["life_context"] == {"on": True, "chars": 57, "error": None, "stored": "notion"}


# --- D2-059 / D2-071: a plan from the chat, one message and one yes --------------


def test_a_plan_from_the_chat_is_checked_on_the_whole_period_and_written_only_after_yes(tmp_path):
    from models import Event
    from test_chat import ScriptedChat

    rig = Rig(tmp_path)
    asked, created = [], []
    december_shift = Event(calendar="lavoro", title="Turno", start=datetime(2026, 12, 2, 17, 0, tzinfo=AMSTERDAM),
                           end=datetime(2026, 12, 2, 23, 0, tzinfo=AMSTERDAM))

    def fetch(start, end):
        asked.append((start, end))
        return [december_shift] if start.month == 12 else []

    rig.live.fetch_events = fetch
    plan = json.dumps({"reasoning": "Chief, prima Betsy:\nla consegna è il 1 feb.", "blocks": [
        {"title": "Betsy · BT-003", "start": "2026-12-01T10:00", "end": "2026-12-01T12:00", "why": "consegna 1 feb"},
        {"title": "Lettura", "start": "2026-12-02T15:30", "end": "2026-12-02T16:30"}]})
    chat = ScriptedChat([("Ecco dicembre.", [("propose_plan", plan)])])
    app = create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                     create_block=lambda title, start, end, description: created.append(title) or "new-id")
    http = TestClient(app)
    body = http.post("/api/chat", json={"message": "pianifica i primi di dicembre", "history": []}).json()
    assert (datetime(2026, 12, 1).date(), datetime(2026, 12, 3).date()) in asked  # the whole period, end included
    plan = body["plan"]
    assert [b["title"] for b in plan["blocks"]] == ["Betsy · BT-003", "Lettura"]
    assert plan["blocks"][1]["warnings"] == ["finisce dopo le 16:00 (giorno di turno)"]
    # D2-074: her reasoning first, whole, then the code's verdict.
    assert plan["fine"] is False
    assert body["reply"].startswith("Chief, prima Betsy:\nla consegna è il 1 feb.\n\n⚠️ Attenta: 1 blocco ha un problema")
    # One message, day by day, her shift in it next to the new block.
    assert "Mer 2/12\n15:30–16:30 🆕 Lettura\n   ⚠ finisce dopo le 16:00 (giorno di turno)\n17:00–23:00 Turno" in body["reply"]
    assert "Ecco dicembre." not in body["reply"]  # the tool's reasoning wins over the side text
    assert "proposals" not in body and created == []  # a proposal writes nothing
    done = http.post("/api/confirm", json={"id": plan["id"]}).json()
    assert done["ok"] is True and done["created"] == 2  # one yes, every block
    assert created == ["Betsy · BT-003", "Lettura"]
    assert http.post("/api/confirm", json={"id": plan["id"]}).status_code == 404  # twice changes nothing more
    assert created == ["Betsy · BT-003", "Lettura"]


def test_a_broken_plan_from_the_model_writes_nothing(tmp_path):
    from test_chat import ScriptedChat

    rig = Rig(tmp_path)
    created = []
    chat = ScriptedChat([("", [("propose_plan", '{"blocks": []}')])])
    app = create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                     create_block=lambda title, start, end, description: created.append(title) or "x")
    body = TestClient(app).post("/api/chat", json={"message": "pianifica", "history": []}).json()
    assert body["reply"].startswith("Non posso proporre questo piano") and "plan" not in body
    assert created == []


def test_a_plan_without_a_reason_is_refused_and_writes_nothing(tmp_path):
    from test_chat import ScriptedChat

    rig = Rig(tmp_path)
    created = []
    plan = json.dumps({"blocks": [{"title": "A", "start": "2026-12-01T10:00", "end": "2026-12-01T11:00"}]})
    chat = ScriptedChat([("", [("propose_plan", plan)])])
    app = create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                     create_block=lambda title, start, end, description: created.append(title) or "x")
    body = TestClient(app).post("/api/chat", json={"message": "pianifica", "history": []}).json()
    assert body["reply"] == "Non posso proporre questo piano: il piano non spiega il perché (manca il ragionamento)."
    assert "plan" not in body and created == []


# --- D2-060: the week's focus -----------------------------------------------------


def test_focus_endpoints_save_the_answer_and_put_it_in_the_chat_prompt(tmp_path):
    from focus import WeekFocus

    rig = Rig(tmp_path)  # NOW is Tuesday 10 November: the question is about this week
    chat = FakeChat("Va bene.")
    focus = WeekFocus()
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, week_focus=focus))
    first = http.get("/api/focus").json()
    assert first["ask"] is True and first["ask_week"] == "2026-11-09" and "questa settimana" in first["question"]
    saved = http.put("/api/focus", json={"week": "2026-11-09", "text": "demo dello Sprint 3"}).json()
    assert saved["ask"] is False and saved["this_focus"] == "demo dello Sprint 3"
    http.post("/api/chat", json={"message": "cosa faccio oggi?", "history": []})
    assert "demo dello Sprint 3" in chat.seen["messages"][0]["content"]
    assert http.put("/api/focus", json={"week": "2026-11-10", "text": "x"}).status_code == 422  # not a Monday
    assert TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None)).get(
        "/api/focus").json() == {"enabled": False}


# --- D2-061: the morning briefing -------------------------------------------------


def test_briefing_is_shown_and_sent_once_per_day_behind_the_pin(tmp_path):
    rig = Rig(tmp_path)
    sent = []
    app = create_app(rig.live, rig.done.append, None, None, "1234", rig.path, web_dir=None,
                     send_note=lambda title, text, at=None, priority=None, link=None: sent.append((title, text, at)))
    http = TestClient(app)
    pin = {"X-Dani-Pin": "1234"}
    assert http.post("/api/briefing/send").status_code == 401  # the schedule needs the PIN too
    shown = http.get("/api/briefing", headers=pin).json()
    assert shown["title"] == "Buongiorno Giulia · martedì 10 novembre" and shown["channel"] is True
    assert "09:00 Lezione MA-AAI" in shown["text"]
    assert http.post("/api/briefing/send", headers=pin).json()["sent"] is True
    assert http.post("/api/briefing/send", headers=pin).json() == {"sent": False, "reason": "già inviato oggi"}
    assert http.post("/api/briefing/send?force=true", headers=pin).json()["sent"] is True
    briefings = [entry for entry in sent if entry[2] is None]
    assert len(briefings) == 2  # the briefing itself, twice (once forced)


def test_without_a_channel_the_briefing_is_shown_but_not_sent(rig):
    assert rig.http.get("/api/briefing").json()["channel"] is False
    assert rig.http.post("/api/briefing/send").status_code == 503


def test_a_failed_send_is_reported_and_can_be_retried(tmp_path):
    rig = Rig(tmp_path)
    calls = []

    def flaky(title, text, at=None, priority=None, link=None):
        calls.append(title)
        if len(calls) == 1:
            raise RuntimeError("ntfy answered HTTP 502")

    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, send_note=flaky))
    assert http.post("/api/briefing/send").status_code == 502
    assert http.post("/api/briefing/send").json()["sent"] is True  # not marked as sent after a failure


def test_the_character_page_goes_into_every_chat_prompt(tmp_path):
    from context import LifeContext

    rig = Rig(tmp_path)
    character = LifeContext(lambda: "Dani chiama Giulia Chief per il lavoro.")
    character.refresh()
    chat = FakeChat("Ok, Chief.")
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, character=character))
    http.post("/api/chat", json={"message": "ciao", "history": []})
    assert "Dani chiama Giulia Chief" in chat.seen["messages"][0]["content"]


# --- D2-063: the day's messages are scheduled with the briefing -------------------


def test_the_morning_send_schedules_the_days_reminders_with_a_delivery_time(tmp_path):
    rig = Rig(tmp_path)  # NOW is 13:21 on Tuesday 10 November
    sent = []
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None,
                                 send_note=lambda title, text, at=None, priority=None, link=None: sent.append((title, at))))
    body = http.post("/api/briefing/send").json()
    later = [(title, at) for title, at in sent if at is not None]
    assert body["scheduled"] == len(later) and body["not_scheduled"] == 0
    assert all(at > NOW for _, at in later)  # nothing in the past
    assert later[-1][0] == "Com'è andata oggi?"


# --- D2-064: the mood diary --------------------------------------------------------


def test_how_she_feels_is_saved_from_the_chat_and_from_the_home(tmp_path):
    from mood import MoodLog
    from test_chat import ScriptedChat

    rig = Rig(tmp_path)
    log = MoodLog()
    chat = ScriptedChat([("Allora oggi andiamo piano, July.", [("record_mood", '{"energy": 2, "sleep": 5, "note": "stanca"}')]),
                         ("Va bene.", [])])
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, mood_log=log))
    body = http.post("/api/chat", json={"message": "sono stanca, ho dormito 5 ore", "history": []}).json()
    assert body["mood"] == {"energy": 2, "sleep": 5.0, "note": "stanca"} and body["reply"].startswith("Allora")
    http.post("/api/chat", json={"message": "cosa faccio?", "history": []})
    assert "bare minimum" in chat.requests[1]["messages"][0]["content"]  # the low day reaches the next answer
    assert http.put("/api/mood", json={"energy": 9}).status_code == 422
    assert http.put("/api/mood", json={"energy": 4}).json()["mood"]["energy"] == 4
    assert rig.done == []  # the diary never touches her Tasks


# --- D2-065: forecasts ---------------------------------------------------------------


def test_forecast_is_served_put_in_the_chat_prompt_and_at_risk_lines_reach_the_briefing(tmp_path, monkeypatch):
    import forecast
    monkeypatch.setattr(forecast, "PORTFOLIO_REVIEWS", (datetime(2026, 11, 10).date(),))  # a real deadline (D2-116)
    from models import Task

    rig = Rig(tmp_path)  # NOW: Tuesday 10 November 13:21
    rig.live.tasks = [Task(id="big", title="Consegna enorme", status="Not Started",
                           deadline=datetime(2026, 11, 10).date(), duration_minutes=900)]
    chat = FakeChat("Ok.")
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None))
    body = http.get("/api/forecast").json()
    assert body["rows"][0]["status"] == "a rischio" and body["error"] is None
    http.post("/api/chat", json={"message": "come sono messa?", "history": []})
    assert "Forecast of her deadlines" in chat.seen["messages"][0]["content"]
    assert "Attenzione" not in http.get("/api/briefing").json()["text"]  # D2-078: risks live in the dashboard


def test_a_tap_on_the_briefing_opens_the_morning_call(tmp_path):
    rig = Rig(tmp_path)
    links = []
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None,
                                 send_note=lambda title, text, at=None, priority=None, link=None: links.append((at, link))))
    http.post("/api/briefing/send")
    assert links[0] == (None, "buongiorno")  # the briefing itself opens #buongiorno
    assert all(link is None for at, link in links[1:])  # reminders open the app normally


# --- D2-067: the wake-up guard ---------------------------------------------------------


def test_wake_counts_snoozes_escalates_and_needs_the_pin(tmp_path):
    rig = Rig(tmp_path)
    sent = []
    http = TestClient(create_app(rig.live, rig.done.append, None, None, "1234", rig.path, web_dir=None,
                                 send_note=lambda title, text, at=None, priority=None, link=None: sent.append((title, priority))))
    pin = {"X-Dani-Pin": "1234"}
    assert http.post("/api/wake", json={"event": "snoozed"}).status_code == 401
    for _ in range(3):
        body = http.post("/api/wake", json={"event": "snoozed"}, headers=pin).json()
    assert body == {"event": "snoozed", "snoozes": 3, "sent": 3}
    assert sent[-3][0] == "Chief. Alzati." and sent[-3][1] == 5
    assert http.post("/api/wake", json={"event": "stopped"}, headers=pin).json()["sent"] == 1
    assert sent[-1][0] == "Brava, July"
    assert http.post("/api/wake", json={"event": "dormo"}, headers=pin).status_code == 422


# --- D2-068: the model priority only on her action ------------------------------------


def test_priority_is_asked_only_when_she_presses_reorder(tmp_path):
    asked = []

    def prioritize(tasks, today, context):
        asked.append(today)
        return {"ok": False, "reason": "test", "priority": None}

    rig = Rig(tmp_path, chat=FakeChat("x"), prioritize=prioritize)
    assert asked == []  # a start (or a wake-up of Render) asks nothing
    assert rig.http.get("/api/state").json()["priority"]["reason"].startswith("regola")
    assert rig.http.post("/api/priority").json() == {"ok": False, "reason": "test"}
    rig.http.post("/api/priority")
    assert len(asked) == 2  # forced every time she presses it


def test_reorder_needs_the_model(rig):
    assert rig.http.post("/api/priority").status_code == 503


# --- D2-069: Telegram -------------------------------------------------------------------


class FakeTelegram(dict):
    def __init__(self, chat_id="42"):
        self.sent, self.to_others, self.answers = [], [], []
        super().__init__(send=lambda text, buttons=None: self.sent.append((text, buttons)),
                         send_to=lambda chat_id, text: self.to_others.append((chat_id, text)),
                         answer=lambda callback_id, text: self.answers.append(text),
                         voice=lambda file_id: b"ogg-bytes", chat_id=chat_id, secret="s3cret")


def _post(http, update, secret="s3cret", header="s3cret"):
    return http.post(f"/telegram/{secret}", json=update, headers={"X-Telegram-Bot-Api-Secret-Token": header})


def test_telegram_needs_the_secret_and_talks_only_to_giulia(tmp_path):
    rig, tg = Rig(tmp_path), FakeTelegram()
    http = TestClient(create_app(rig.live, rig.done.append, FakeChat("Ciao July."), None, None, rig.path, web_dir=None, telegram=tg))
    assert _post(http, {}, secret="wrong").status_code == 404
    assert _post(http, {}, header="wrong").status_code == 404
    _post(http, {"message": {"chat": {"id": 7}, "text": "chi sei?"}})
    assert tg.sent == [] and tg.to_others == []  # a stranger gets nothing
    _post(http, {"message": {"chat": {"id": 42}, "text": "come sto messa oggi?"}})
    assert tg.sent == [("Ciao July.", None)]


def test_before_the_chat_id_is_set_dani_only_says_it(tmp_path):
    rig, tg = Rig(tmp_path), FakeTelegram(chat_id=None)
    http = TestClient(create_app(rig.live, rig.done.append, FakeChat("x"), None, None, rig.path, web_dir=None, telegram=tg))
    _post(http, {"message": {"chat": {"id": 42}, "text": "ciao"}})
    assert tg.to_others == [("42", "Ciao! Il tuo chat id è 42: mettilo su Render come TELEGRAM_CHAT_ID.")]
    assert tg.sent == []


def test_a_voice_message_goes_through_whisper_and_a_proposal_comes_with_buttons(tmp_path):
    from test_chat import FakeWhisper, ScriptedChat

    rig, tg = Rig(tmp_path), FakeTelegram()
    task = '{"title": "Comprare le lenti", "area": "Personal"}'
    rig.live.tasks[0] = rig.live.tasks[0].model_copy(update={"area": "Personal"})
    chat = ScriptedChat([("", [("propose_task", task)])])
    created = []
    app = create_app(rig.live, rig.done.append, chat, FakeWhisper("nuovo task comprare le lenti"), None, rig.path,
                     web_dir=None, telegram=tg, create_task=lambda *a: created.append(a) or rig.live.tasks[0])
    http = TestClient(app)
    _post(http, {"message": {"chat": {"id": 42}, "voice": {"file_id": "v1"}}})
    assert chat.requests[0]["messages"][-1]["content"] == "nuovo task comprare le lenti"
    card_text, buttons = tg.sent[-1]
    assert "Comprare le lenti" in card_text and buttons[0][0] == "Conferma" and buttons[1][0] == "Rifiuta"
    proposal_id = buttons[0][1][2:]
    assert created == []  # nothing written before the button
    _post(http, {"callback_query": {"id": "q1", "data": f"c:{proposal_id}", "message": {"chat": {"id": 42}}}})
    assert len(created) == 1 and tg.answers[-1].startswith(("Fatto", "Scritto"))


def test_the_minute_clock_sends_due_reminders_once_even_after_a_restart(tmp_path):
    from datetime import timedelta

    rig, tg, memory = Rig(tmp_path), FakeTelegram(), FakeMemory()  # NOW is 13:21; the fixture week has timed events
    memory.kv["briefing_sent"] = NOW.date().isoformat()  # the 06:30 message already went out (D2-089)
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg, memory=memory)
    day_end = NOW.replace(hour=23, minute=59)
    sent = 0
    moment = NOW
    while moment < day_end:
        moment += timedelta(minutes=1)
        sent += app.state.tick(moment)
    assert sent == len(tg.sent) and sent >= 1
    assert any("com'è andata" in text for text, _ in tg.sent)
    rig.live.clock = lambda: day_end  # Render restarts at 23:59
    again = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=FakeTelegram(),
                       memory=memory)
    assert again.state.tick(day_end + timedelta(seconds=30)) == 0  # nothing earlier is sent twice


def test_with_telegram_the_briefing_and_the_wake_up_go_there(tmp_path):
    rig, tg = Rig(tmp_path), FakeTelegram()
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg))
    body = http.post("/api/briefing/send").json()
    assert body["sent"] is True and body["scheduled"] == 0  # the clock sends the reminders, not ntfy
    assert tg.sent[0][0].startswith("Buongiorno Giulia")
    http.post("/api/wake", json={"event": "snoozed"})
    assert "sveglia" in tg.sent[-1][0]
    assert http.get("/healthz").json() == {"ok": True}


# --- D2-070: the wake-up call ------------------------------------------------------------


def _caller(calls, wake_time="06:45"):
    from twilio_client import is_from_twilio

    return {"call": lambda url: calls.append(url) or "CA1", "base_url": "https://dani", "secret": "tw1",
            "verify": lambda url, params, given: is_from_twilio("auth", url, params, given), "wake_time": wake_time}


def _signed(http, path, params):
    from urllib.parse import urlencode

    from twilio_client import signature

    return http.post(path, content=urlencode(params), headers={
        "Content-Type": "application/x-www-form-urlencoded",
        "X-Twilio-Signature": signature("auth", f"https://dani{path}", params)})


def test_the_wake_call_starts_at_wake_time_and_stops_when_she_solves_it(tmp_path):
    from datetime import timedelta

    rig, calls = Rig(tmp_path), []
    morning_time = NOW.replace(hour=6, minute=45)
    rig.live.clock = lambda: morning_time
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, caller=_caller(calls))
    http = TestClient(app)
    app.state.tick(morning_time - timedelta(minutes=1))
    assert calls == []
    app.state.tick(morning_time)
    assert calls == ["https://dani/twilio/tw1/voice"]
    assert http.post("/twilio/tw1/voice").status_code == 403  # not signed by Twilio
    question = _signed(http, "/twilio/tw1/voice", {"CallSid": "CA1"}).text
    assert "Quanto fa" in question and "Buongiorno July" in question
    a, b = question.split("Quanto fa ")[1].split("?")[0].split(" per ")
    done = _signed(http, "/twilio/tw1/answer", {"CallSid": "CA1", "Digits": str(int(a) * int(b))}).text
    assert "Brava July" in done
    app.state.tick(morning_time + timedelta(minutes=5))
    assert len(calls) == 1  # awake: no more calls


def test_a_real_twilio_request_with_empty_fields_is_accepted(tmp_path):
    # Twilio sends empty fields (CallerCity=, FromState=) and signs them too.
    rig = Rig(tmp_path)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None,
                                 caller=_caller([], wake_time=None)))
    answer = _signed(http, "/twilio/tw1/voice", {"CallSid": "CA1", "CallerCity": "", "FromState": ""})
    assert answer.status_code == 200 and "Quanto fa" in answer.text


def test_a_snooze_rings_her_at_once(tmp_path):
    rig, calls = Rig(tmp_path), []
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None,
                                 caller=_caller(calls, wake_time=None)))
    assert http.post("/api/wake", json={"event": "snoozed"}).status_code == 200
    assert len(calls) == 1
    assert http.post("/twilio/wrong/voice").status_code == 404


# --- V1: memory, mail, Fitbit ------------------------------------------------------------


class FakeMemory:
    def __init__(self):
        self.messages, self.events, self.reacted, self.measures, self.kv = [], [], [], [], {}
        self.reacted_at = []

    def log_message(self, channel, role, content):
        self.messages.append((channel, role, content))

    def recent_messages(self, channel, limit=24):
        return [{"role": r, "content": c} for ch, r, c in self.messages if ch == channel][-limit:]

    def log_event(self, kind, ref="", detail=None):
        self.events.append((kind, ref))
        return len(self.events)

    def react(self, event_id, reaction, at):
        self.reacted.append((event_id, reaction))
        self.reacted_at.append(at)

    def put_measure(self, day, name, value, source):
        self.measures.append((name, value, source))

    def reactions(self, since):
        return [{"kind": k, "reaction": None} for k, _ in self.events]

    def get(self, key):
        return self.kv.get(key)

    def put(self, key, value):
        self.kv[key] = value


def test_conversations_are_remembered_and_telegram_history_survives_a_restart(tmp_path):
    from test_chat import ScriptedChat

    rig, memory = Rig(tmp_path), FakeMemory()
    http = TestClient(create_app(rig.live, rig.done.append, FakeChat("Ciao July."), None, None, rig.path,
                                 web_dir=None, memory=memory))
    http.post("/api/chat", json={"message": "ciao", "history": []})
    assert memory.messages == [("app", "user", "ciao"), ("app", "assistant", "Ciao July.")]
    memory.messages.append(("telegram", "user", "ho dormito male"))
    memory.messages.append(("telegram", "assistant", "Oggi piano, allora."))
    chat = FakeChat("Me lo ricordo.")
    restarted = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                                      memory=memory, telegram=FakeTelegram()))
    _post(restarted, {"message": {"chat": {"id": 42}, "text": "come mi sentivo stamattina?"}})
    sent = chat.seen["messages"]
    assert {"role": "user", "content": "ho dormito male"} in sent  # read back from the memory, not lost


def test_reminders_have_done_and_not_done_buttons_and_her_reaction_is_recorded(tmp_path):
    from datetime import timedelta

    from models import Event

    rig, memory, tg = Rig(tmp_path), FakeMemory(), FakeTelegram()
    memory.kv["briefing_sent"] = NOW.date().isoformat()  # the 06:30 message already went out (D2-089)
    rig.live.events = [Event(calendar="personale", title="Dentista", start=NOW.replace(hour=15, minute=0, second=0),
                             end=NOW.replace(hour=16, minute=0, second=0))]
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg, memory=memory)
    moment = NOW
    while not any(buttons for _, buttons in tg.sent) and moment < NOW.replace(hour=23):
        moment += timedelta(minutes=1)
        app.state.tick(moment)
    text, buttons = next((t, b) for t, b in tg.sent if b)
    assert [label for label, _ in buttons] == ["Fatto", "Non fatto"]  # D2-090: no "Posticipa"
    http = TestClient(app)
    _post(http, {"callback_query": {"id": "q", "data": buttons[1][1], "message": {"chat": {"id": 42}}}})
    assert memory.reacted[-1][1] == "not_done" and tg.answers[-1] == "Segnato: non fatto."
    tapped = NOW.replace(hour=15, minute=7)
    rig.live.clock = lambda: tapped
    _post(http, {"callback_query": {"id": "q2", "data": buttons[0][1], "message": {"chat": {"id": 42}}}})
    assert memory.reacted[-1][1] == "done" and memory.reacted_at[-1] == tapped  # the tap is when she did it
    assert tg.answers[-1] == "Segnato: fatto alle 15:07. Brava."
    assert http.get("/api/memory/summary").json()["enabled"] is True


def test_an_old_posticipa_button_saves_nothing_and_queues_nothing(tmp_path):
    rig, memory, tg = Rig(tmp_path), FakeMemory(), FakeTelegram()
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg, memory=memory)
    _post(TestClient(app), {"callback_query": {"id": "q", "data": "e:7:snoozed", "message": {"chat": {"id": 42}}}})
    assert memory.reacted == [] and tg.answers[-1].startswith("Questo bottone non c'è più")
    assert app.state.tick(NOW + timedelta(minutes=20)) == 0  # no "te lo ricordo" 15 minutes later


def test_mail_and_sleep_stay_out_of_the_morning_message_and_a_short_night_reaches_the_chat(tmp_path):
    from mail_client import parse_message
    from test_mail_client import raw

    rig, memory = Rig(tmp_path), FakeMemory()

    class FakeFitbit:
        def read_day(self, day):
            return {"sleep_hours": 5.2, "sleep_efficiency": 80, "steps": 4000, "resting_hr": 60}

    mail = lambda since: [parse_message(raw("Gianluca <g@bar.it>", "Sito"))]
    chat = FakeChat("Piano leggero.")
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                                 memory=memory, mail=mail, fitbit=FakeFitbit()))
    text = http.get("/api/briefing").json()["text"]
    assert "Fitbit" not in text and "Gianluca" not in text  # D2-078: the morning message is only the day
    http.post("/api/chat", json={"message": "cosa faccio oggi?", "history": []})
    assert "A short night" in chat.seen["messages"][0]["content"]
    assert ("sleep_hours", 5.2, "fitbit") in memory.measures


def test_fitbit_connect_needs_the_pin_and_a_valid_state(tmp_path):
    rig = Rig(tmp_path)

    class FakeFitbit:
        client_id, redirect_uri, codes = "CID", "https://dani/fitbit/callback", []

        def connect(self, code, redirect_uri):
            self.codes.append(code)

    fitbit = FakeFitbit()
    http = TestClient(create_app(rig.live, rig.done.append, None, None, "1234", rig.path, web_dir=None, fitbit=fitbit),
                      follow_redirects=False)
    assert http.get("/fitbit/connect").status_code == 401
    jump = http.get("/fitbit/connect?key=1234")
    assert jump.status_code == 307 and jump.headers["location"].startswith("https://www.fitbit.com/oauth2/authorize")
    state = jump.headers["location"].split("state=")[1].split("&")[0]
    assert http.get("/fitbit/callback?code=C1&state=wrong").status_code == 400
    assert http.get(f"/fitbit/callback?code=C1&state={state}").json()["ok"] is True and fitbit.codes == ["C1"]


def test_a_broken_memory_never_stops_dani(tmp_path):
    class Broken(FakeMemory):
        def log_message(self, *args):
            raise RuntimeError("memory could not be reached")

    rig = Rig(tmp_path)
    http = TestClient(create_app(rig.live, rig.done.append, FakeChat("Eccomi."), None, None, rig.path,
                                 web_dir=None, memory=Broken()))
    assert http.post("/api/chat", json={"message": "ciao", "history": []}).json()["reply"] == "Eccomi."


# --- D2-079: "ho finito X" marks the tasks Done, with Annulla ------------------------


def _done_app(tmp_path, rounds, telegram=None):
    from test_chat import ScriptedChat

    rig, statuses = Rig(tmp_path), []
    chat = ScriptedChat(rounds)
    app = create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, telegram=telegram,
                     set_status=lambda task_id, status: statuses.append((task_id, status)))
    return rig, statuses, chat, TestClient(app)


def test_her_words_mark_the_named_tasks_done_and_annulla_puts_them_back(tmp_path):
    rig, statuses, chat, http = _done_app(tmp_path, [("Brava.", [("mark_done", '{"tasks": ["t1"]}')])])
    first = rig.http.get("/api/state").json()["tasks"][0]
    body = http.post("/api/chat", json={"message": "ho chiuso la teoria", "history": []}).json()
    assert any(tool["function"]["name"] == "mark_done" for tool in chat.requests[0]["tools"])
    assert "- t1: " in chat.requests[0]["messages"][0]["content"]
    assert rig.done == [first["id"]]  # written at once, no Conferma (her decision b)
    assert body["reply"] == f"Brava.\n\nSegnato come fatto in Notion:\n• {first['title']}"
    undone = http.post("/api/undo", json={"id": body["undo"]["id"]}).json()
    assert undone == {"ok": True, "message": "Annullato: i task sono tornati com'erano."}
    assert statuses == [(first["id"], first["status"])]
    assert http.post("/api/undo", json={"id": body["undo"]["id"]}).status_code == 404  # once


def test_a_reference_that_is_not_an_open_task_marks_nothing(tmp_path):
    rig, statuses, _, http = _done_app(tmp_path, [("", [("mark_done", '{"tasks": ["t99"]}')])])
    body = http.post("/api/chat", json={"message": "ho finito tutto", "history": []}).json()
    assert body["reply"] == "Non ho segnato niente: non trovo il task 't99' tra quelli aperti."
    assert rig.done == [] and "undo" not in body


def test_a_failed_write_is_named_and_nothing_to_undo_when_all_fail(tmp_path):
    from test_chat import ScriptedChat

    def refuse(task_id):
        raise RuntimeError("Notion did not confirm")

    rig = Rig(tmp_path)
    chat = ScriptedChat([("", [("mark_done", '{"tasks": ["t1"]}')])])
    http = TestClient(create_app(rig.live, refuse, chat, None, None, rig.path, web_dir=None,
                                 set_status=lambda *a: True))
    body = http.post("/api/chat", json={"message": "fatto", "history": []}).json()
    assert body["reply"] == "Non sono riuscita a segnare niente in Notion." and "undo" not in body


def test_without_set_status_the_chat_cannot_mark_tasks(tmp_path):
    from test_chat import ScriptedChat

    rig = Rig(tmp_path)
    chat = ScriptedChat([("Ok.", [])])
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                                 create_task=lambda *a: None))
    http.post("/api/chat", json={"message": "ho finito", "history": []})
    assert all(tool["function"]["name"] != "mark_done" for tool in chat.requests[0]["tools"])


def test_on_telegram_the_answer_has_annulla_and_the_button_undoes(tmp_path):
    tg = FakeTelegram()
    rig, statuses, _, http = _done_app(tmp_path, [("", [("mark_done", '{"tasks": ["t1"]}')])], telegram=tg)
    _post(http, {"message": {"chat": {"id": 42}, "text": "ho chiuso G00"}})
    text, buttons = tg.sent[-1]
    assert text.startswith("Segnato come fatto in Notion:") and buttons[0][0] == "Annulla"
    _post(http, {"callback_query": {"id": "q", "data": buttons[0][1], "message": {"chat": {"id": 42}}}})
    assert len(statuses) == 1 and tg.answers[-1] == "Annullato: i task sono tornati com'erano."


# --- D2-080: the week review after "ho finito" and in the evening ---------------------


def _review_rig(tmp_path, rounds, telegram=None, g00_closed=False):
    """Her case in small: G00 is closed now, an old G00 block sits on Thursday 12, G02 is due without a block."""
    from models import Task
    from test_chat import ScriptedChat

    tasks = [Task(id="g00", title="Betsy · G00 Foundations", status="In Progress", deadline=NOW.date()),
             Task(id="g02", title="Betsy · G02 MCP + RAG", status="Not Started",
                  deadline=(NOW + timedelta(days=5)).date())]
    if g00_closed:
        tasks = tasks[1:]
    old = Event(calendar="studio", title="Betsy · G00 · ripasso",
                start=datetime(2026, 11, 12, 10, 0, tzinfo=AMSTERDAM), end=datetime(2026, 11, 12, 12, 0, tzinfo=AMSTERDAM))
    calendar = [old]
    live = Live(lambda: list(tasks), lambda start, end: [e for e in calendar if start <= e.start.date() < end],
                lambda *a: {"ok": False, "reason": "no model", "priority": None}, clock=lambda: NOW)
    live.refresh("all")
    created, deleted, chat = [], [], ScriptedChat(rounds)

    def mark(task_id):
        tasks[:] = [t for t in tasks if t.id != task_id]

    def delete(event):
        deleted.append(event.title)
        calendar.remove(event)

    app = create_app(live, mark, chat, None, None, str(tmp_path / "s.json"), web_dir=None, telegram=telegram,
                     set_status=lambda *a: True, create_block=lambda title, start, end, description: created.append(title) or "id",
                     delete_event=delete)
    return TestClient(app), app, chat, created, deleted


PLAN_OVER_THE_OLD_BLOCK = json.dumps({"reasoning": "Chief, G00 è chiusa: giovedì passa a G02, scade il 15.",
                                      "blocks": [{"title": "Betsy · G02", "start": "2026-11-12T10:00",
                                                  "end": "2026-11-12T12:00"}]})


def test_after_ho_finito_dani_no_longer_proposes_the_week(tmp_path):
    # D2-130 (her 7 Dec) replaces the D2-080 replan after "ho finito": one question, no plan,
    # the model is asked nothing more. The old G00 block is left to Sunday's plan.
    http, _, chat, created, deleted = _review_rig(tmp_path, [
        ("", [("mark_done", '{"tasks": ["t1"]}')]),
        ("", [("propose_plan", PLAN_OVER_THE_OLD_BLOCK)])])
    body = http.post("/api/chat", json={"message": "ho chiuso G00", "history": []}).json()
    assert len(chat.requests) == 1 and "plan" not in body["followup"]
    assert body["followup"]["reply"].endswith("vuoi anticipare «Betsy · G02 MCP + RAG»?")
    assert created == [] and deleted == []


def test_when_nothing_changed_there_is_no_second_plan(tmp_path):
    from models import Task
    from test_chat import ScriptedChat

    rig = Rig(tmp_path)
    rig.live.fetch_tasks = lambda: [Task(id="x", title="Senza scadenza", status="Not Started")]
    rig.live.refresh("notion")
    rig.live.events, rig.live.later_events = [], []
    chat = ScriptedChat([("", [("mark_done", '{"tasks": ["t1"]}')])])
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                                 set_status=lambda *a: True, create_block=lambda *a: "id"))
    rig.live.fetch_events = lambda start, end: [Event(calendar="studio", title=f"Blocco {d}",
                                                      start=datetime(2026, 11, d, 10, tzinfo=AMSTERDAM),
                                                      end=datetime(2026, 11, d, 11, tzinfo=AMSTERDAM))
                                                for d in range(11, 18)]
    rig.live.refresh("calendar")
    body = http.post("/api/chat", json={"message": "fatto", "history": []}).json()
    assert "followup" not in body and len(chat.requests) == 1


def test_on_telegram_the_annulla_message_is_followed_by_one_short_question(tmp_path):
    tg = FakeTelegram()
    http, _, _, _, _ = _review_rig(tmp_path, [("", [("mark_done", '{"tasks": ["t1"]}')]),
                                              ("", [("propose_plan", PLAN_OVER_THE_OLD_BLOCK)])], telegram=tg)
    _post(http, {"message": {"chat": {"id": 42}, "text": "ho chiuso G00"}})
    assert [buttons[0][0] for _, buttons in tg.sent[-2:]] == ["Annulla", "Sì"]
    assert "Tolgo" not in tg.sent[-1][0]


def test_a_weekday_evening_check_in_brings_no_week_plan(tmp_path):
    tg = FakeTelegram()
    _, app, chat, _, _ = _review_rig(tmp_path, [("", [("propose_plan", PLAN_OVER_THE_OLD_BLOCK)])], telegram=tg)
    app.state.tick(NOW.replace(hour=21, minute=0, second=30))  # NOW is a Tuesday
    assert chat.requests == [] and any("com'è andata" in text for text, _ in tg.sent)


def test_the_sunday_evening_check_in_brings_the_week_review(tmp_path):
    tg = FakeTelegram()
    _, app, chat, _, _ = _review_rig(tmp_path, [("", [("propose_plan", PLAN_OVER_THE_OLD_BLOCK)])], telegram=tg)
    sunday = NOW.replace(day=15, hour=20, minute=59, second=30)
    app.state.tick(sunday - timedelta(minutes=1))
    app.state.tick(sunday + timedelta(minutes=1))
    assert chat.requests[0]["messages"][-1]["content"].startswith("È sera: guardiamo i prossimi giorni.")
    assert tg.sent[-1][1][0][0] == "Conferma tutto"


def test_the_home_mail_comes_in_reading_order_with_its_reason(tmp_path):
    from mail_client import parse_message
    from test_mail_client import raw

    rig = Rig(tmp_path)
    mail = lambda since: [parse_message(raw("Shop <s@shop.it>", "Sconti")) | {"newsletter": True},
                          parse_message(raw("Gianluca <g@bar.it>", "Re: Sito"))]
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, mail=mail))
    messages = http.get("/api/state").json()["mail"]["messages"]
    assert [(m["subject"], m["why"]) for m in messages] == [("Re: Sito", "risposta"), ("Sconti", "newsletter")]


# --- D2-082: "ripianificami" is a whole plan, and every plan sees the week review ------


def test_a_plan_she_asks_for_sees_the_review_and_removes_the_old_blocks(tmp_path):
    http, _, chat, created, deleted = _review_rig(tmp_path, [("", [("propose_plan", PLAN_OVER_THE_OLD_BLOCK)])],
                                                  g00_closed=True)
    body = http.post("/api/chat", json={"message": "ripianificami la settimana", "history": []}).json()
    system = chat.requests[0]["messages"][0]["content"]
    assert "Week review by code" in system and "Betsy · G00 · ripasso (gio 12/11)" in system
    assert [old["title"] for old in body["plan"]["remove"]] == ["Betsy · G00 · ripasso"]
    assert body["plan"]["blocks"][0]["warnings"] == []
    http.post("/api/confirm", json={"id": body["plan"]["id"]})
    assert created == ["Betsy · G02"] and deleted == ["Betsy · G00 · ripasso"]


def test_a_request_to_plan_offers_only_the_plan_and_the_reads(tmp_path):
    from server import asks_for_a_plan

    assert asks_for_a_plan("Ripianificami il resto della settimana.") and asks_for_a_plan("organizzami domani")
    assert asks_for_a_plan("Pianifica dicembre") and not asks_for_a_plan("sposta la call di domani alle 16")
    http, _, chat, _, _ = _review_rig(tmp_path, [("", [("propose_plan", PLAN_OVER_THE_OLD_BLOCK)]),
                                                 ("Ok.", [])])
    http.post("/api/chat", json={"message": "Ripianificami la settimana", "history": []})
    assert [tool["function"]["name"] for tool in chat.requests[0]["tools"]] == ["propose_plan"]
    http.post("/api/chat", json={"message": "ho chiuso G02", "history": []})
    assert "mark_done" in [tool["function"]["name"] for tool in chat.requests[1]["tools"]]  # other messages: all tools


def test_a_voice_with_mood_and_finished_tasks_saves_both(tmp_path):
    from mood import MoodLog
    from test_chat import ScriptedChat

    rig, statuses = Rig(tmp_path), []
    diary = MoodLog(None)
    chat = ScriptedChat([("", [("record_mood", '{"energy": 1, "note": "stanca"}'), ("mark_done", '{"tasks": ["t1"]}')])])
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, mood_log=diary,
                                 set_status=lambda *a: statuses.append(a)))
    first = rig.http.get("/api/state").json()["tasks"][0]
    body = http.post("/api/chat", json={"message": "sono a pezzi ma ho chiuso la teoria", "history": []}).json()
    assert rig.done == [first["id"]] and body["mood"]["energy"] == 1
    assert body["reply"].startswith("Segnato: energia 1/5.\n\nSegnato come fatto in Notion:") and body["undo"]


def test_a_failing_source_is_named_not_called_the_model(tmp_path):
    class Broken:
        def __init__(self):
            self.chat = type("C", (), {"completions": type("X", (), {"create": staticmethod(self.boom)})()})()

        @staticmethod
        def boom(**kwargs):
            raise RuntimeError("Google Calendar answered HTTP 500")

    rig = Rig(tmp_path)
    http = TestClient(create_app(rig.live, rig.done.append, Broken(), None, None, rig.path, web_dir=None,
                                 create_task=lambda *a: None))
    response = http.post("/api/chat", json={"message": "ciao", "history": []})
    assert response.status_code == 502
    assert response.json()["detail"] == "una fonte non ha risposto: Google Calendar answered HTTP 500"


# --- D2-087: Telegram's repeats of a slow answer are dropped ----------------------------


def test_the_same_telegram_update_sent_seven_times_gets_one_answer(tmp_path):
    rig, tg = Rig(tmp_path), FakeTelegram()
    chat = FakeChat("Ecco la settimana.")
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None, telegram=tg))
    for _ in range(7):
        assert _post(http, {"update_id": 501, "message": {"chat": {"id": 42}, "text": "pianifichiamo la settimana"}}).json() == {"ok": True}
    assert [text for text, _ in tg.sent] == ["Ecco la settimana."]
    _post(http, {"update_id": 502, "message": {"chat": {"id": 42}, "text": "e domani?"}})
    assert len(tg.sent) == 2  # a new update is answered


# --- D2-089: the morning message from Dani's own clock -----------------------------------


def test_the_minute_clock_sends_the_briefing_at_0630_once(tmp_path):
    rig, tg = Rig(tmp_path), FakeTelegram()
    dawn = NOW.replace(hour=6, minute=0, second=10)
    rig.live.clock = lambda: dawn
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg)
    for minute in range(1, 30):  # 06:01 ... 06:29: nothing yet
        app.state.tick(dawn + timedelta(minutes=minute))
    assert not any(text.startswith("Buongiorno") for text, _ in tg.sent)
    at_0630 = NOW.replace(hour=6, minute=30, second=10)
    rig.live.clock = lambda: at_0630
    app.state.tick(at_0630)
    assert [text for text, _ in tg.sent if text.startswith("Buongiorno")] != []
    for minute in range(1, 120):  # the rest of the morning: never a second one
        app.state.tick(at_0630 + timedelta(minutes=minute))
    assert sum(text.startswith("Buongiorno") for text, _ in tg.sent) == 1


def _mornings(tg):
    return [text for text, _ in tg.sent if text.startswith("Buongiorno")]


def test_a_restart_after_0630_does_not_send_the_briefing_again(tmp_path):
    rig, tg, memory = Rig(tmp_path), FakeTelegram(), FakeMemory()
    memory.kv["briefing_sent"] = NOW.date().isoformat()  # it went out at 06:30, before the restart
    ten = NOW.replace(hour=10, minute=0, second=0)
    rig.live.clock = lambda: ten  # Render restarts at 10:00
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg, memory=memory)
    for minute in range(1, 60):
        app.state.tick(ten + timedelta(minutes=minute))
    assert _mornings(tg) == []


def test_asleep_at_0630_the_briefing_goes_out_at_the_first_awake_minute(tmp_path):
    # Her case of 2 Dec: Render free slept at 06:30. Her words: "lo manda lo stesso".
    rig, tg, memory = Rig(tmp_path), FakeTelegram(), FakeMemory()
    late = NOW.replace(hour=10, minute=15, second=0)
    rig.live.clock = lambda: late
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg, memory=memory)
    app.state.tick(late)
    assert len(_mornings(tg)) == 1
    assert memory.kv["briefing_sent"] == NOW.date().isoformat()  # a restart today will know
    for minute in range(1, 60):
        app.state.tick(late + timedelta(minutes=minute))
    assert len(_mornings(tg)) == 1


def test_a_failed_briefing_is_tried_again_after_ten_minutes_not_every_minute(tmp_path):
    rig, memory = Rig(tmp_path), FakeMemory()
    tg, calls = FakeTelegram(), []

    def flaky(text, buttons=None):
        calls.append(text)
        if len(calls) == 1:
            raise RuntimeError("Telegram answered HTTP 502")
        tg.sent.append((text, buttons))

    tg["send"] = flaky
    at = NOW.replace(hour=6, minute=30, second=10)
    rig.live.clock = lambda: at
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg, memory=memory)
    for minute in range(0, 10):  # 06:30 ... 06:39: one try, failed
        app.state.tick(at + timedelta(minutes=minute))
    assert len(calls) == 1 and _mornings(tg) == []
    assert "briefing_sent" not in memory.kv
    app.state.tick(at + timedelta(minutes=10))  # 06:40: the second try goes out
    assert len(_mornings(tg)) == 1


# --- D2-121: "quanto ci hai messo?" after she marks a task Done ------------------------


def _timed_app(tmp_path, rounds=(), telegram=None, refuse=False, memory=None):
    from test_chat import ScriptedChat

    rig, saved = Rig(tmp_path), []

    def set_actual_time(task_id, minutes):
        if refuse:
            raise RuntimeError("Notion did not confirm Actual Time")
        saved.append((task_id, minutes))
        return True

    app = create_app(rig.live, rig.done.append, ScriptedChat(list(rounds)), None, None, rig.path, web_dir=None,
                     telegram=telegram, set_status=lambda *a: True, set_actual_time=set_actual_time,
                     memory=memory)
    return rig, saved, TestClient(app)


def test_a_tick_asks_the_time_and_her_answer_is_saved_in_notion(tmp_path):
    rig, saved, http = _timed_app(tmp_path)
    answer = http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id}).json()
    assert answer["ask_time"] == [{"id": TASKS[0].id, "title": TASKS[0].title}]
    body = http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "1h30"}).json()
    assert saved == [(TASKS[0].id, 90)]
    assert body["message"] == f"Segnato: 1 h 30 per «{TASKS[0].title}». Imparo."


# --- D2-129: a second answer overwrites the first ------------------------------------


def test_a_second_answer_overwrites_the_time_and_says_so(tmp_path):
    rig, saved, http = _timed_app(tmp_path)
    http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id})
    first = http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "2 ore"}).json()
    assert first["message"] == f"Segnato: 2 h per «{TASKS[0].title}». Imparo."
    again = http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "4 ore"}).json()
    assert saved == [(TASKS[0].id, 120), (TASKS[0].id, 240)]  # Notion gets the new value
    assert again["minutes"] == 240 and again["message"] == f"Dato sovrascritto: 4 h per «{TASKS[0].title}»."


def test_on_telegram_another_time_button_overwrites_the_first(tmp_path):
    tg = FakeTelegram()
    rig, saved, http = _timed_app(tmp_path, [("", [("mark_done", '{"tasks": ["t1"]}')])], telegram=tg)
    first = rig.http.get("/api/state").json()["tasks"][0]
    _post(http, {"message": {"chat": {"id": 42}, "text": "ho chiuso la teoria"}})
    _post(http, {"callback_query": {"id": "q1", "data": f"t:{first['id']}:120", "message": {"chat": {"id": 42}}}})
    _post(http, {"callback_query": {"id": "q2", "data": f"t:{first['id']}:240", "message": {"chat": {"id": 42}}}})
    assert saved == [(first["id"], 120), (first["id"], 240)]
    assert tg.answers[-1] == f"Dato sovrascritto: 4 h per «{first['title']}»."


def test_the_question_and_the_saved_time_survive_a_restart(tmp_path):
    memory = FakeMemory()
    rig, saved, http = _timed_app(tmp_path, memory=memory)
    http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id})
    http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "2 ore"})
    rig, saved, http = _timed_app(tmp_path, memory=memory)  # Render restarted: a new app, the same memory
    again = http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "4 ore"}).json()
    assert saved == [(TASKS[0].id, 240)] and again["message"].startswith("Dato sovrascritto: 4 h")
    assert json.loads(memory.kv["asked_time:" + TASKS[0].id]) == {"title": TASKS[0].title, "minutes": 240}


def test_after_a_restart_a_task_never_asked_or_a_broken_record_is_still_refused(tmp_path):
    memory = FakeMemory()
    memory.kv["asked_time:t-broken"] = "not json"
    memory.kv["asked_time:t-empty"] = json.dumps({"minutes": 60})  # no title
    rig, saved, http = _timed_app(tmp_path, memory=memory)
    for task_id in ("t-never", "t-broken", "t-empty"):
        answer = http.post("/api/actual-time", json={"task_id": task_id, "text": "2 ore"})
        assert answer.status_code == 404 and "non ho chiesto il tempo" in answer.json()["detail"]
    assert saved == []


def test_an_answer_without_a_duration_a_task_not_asked_and_a_failed_save_are_refused(tmp_path):
    rig, saved, http = _timed_app(tmp_path)
    assert http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "2 ore"}).status_code == 404
    http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id})
    bad = http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "boh"})
    assert bad.status_code == 422 and "non trovo una durata" in bad.json()["detail"] and saved == []
    rig, saved, http = _timed_app(tmp_path, refuse=True)
    http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id})
    assert http.post("/api/actual-time", json={"task_id": TASKS[0].id, "text": "2 ore"}).status_code == 502


def test_without_the_notion_write_nothing_is_asked(rig):
    assert "ask_time" not in rig.http.post("/api/tick", json={"kind": "task", "id": TASKS[0].id}).json()


def test_on_telegram_ho_finito_asks_the_time_with_buttons_and_a_typed_answer(tmp_path):
    tg = FakeTelegram()
    rig, saved, http = _timed_app(tmp_path, [("", [("mark_done", '{"tasks": ["t1"]}')])] * 2, telegram=tg)
    first = rig.http.get("/api/state").json()["tasks"][0]
    _post(http, {"message": {"chat": {"id": 42}, "text": "ho chiuso la teoria"}})
    question, buttons = tg.sent[1]
    assert question.startswith(f"Quanto ci hai messo per «{first['title']}»?")
    assert buttons[2] == ("2 h", f"t:{first['id']}:120")
    _post(http, {"message": {"chat": {"id": 42}, "text": "ci ho messo 3 ore"}})  # typed, not a button
    assert saved == [(first["id"], 180)] and tg.sent[-1][0].startswith("Segnato: 3 h")


def test_on_telegram_a_time_button_saves_and_another_message_drops_the_question(tmp_path):
    from test_chat import ScriptedChat

    tg = FakeTelegram()
    rig, saved, http = _timed_app(tmp_path, [("", [("mark_done", '{"tasks": ["t1"]}')]), ("Ciao.", [])], telegram=tg)
    first = rig.http.get("/api/state").json()["tasks"][0]
    _post(http, {"message": {"chat": {"id": 42}, "text": "ho chiuso la teoria"}})
    _post(http, {"message": {"chat": {"id": 42}, "text": "com'è domani?"}})  # not a duration: a normal message
    assert saved == [] and tg.sent[-1][0] == "Ciao."
    _post(http, {"callback_query": {"id": "q", "data": f"t:{first['id']}:60", "message": {"chat": {"id": 42}}}})
    assert saved == [(first["id"], 60)] and tg.answers[-1].startswith("Segnato: 1 h")


# --- D2-125: "riprogrammala a domani" ------------------------------------------------

def test_postpone_removes_the_future_blocks_and_saves_the_day_after_her_yes(tmp_path):
    from test_chat import ScriptedChat
    from store import read_settings

    study = Task(id="t-study", title="Studio AI · BE-02", status="In Progress", duration_minutes=120)
    chat = ScriptedChat([("Va bene.", [("postpone_task", json.dumps({"tasks": ["t1"], "from_day": "2026-11-12"}))])])
    rig = CalendarRig(tmp_path, chat=chat, tasks=[study])
    rig.calendar.append(Event(calendar="studio", title="Studio AI · BE-02", uid="b", api_id="blk-9",
                              calendar_id="c-s", start=at(10, 15), end=at(10, 17)))
    rig.live.refresh("calendar")
    answer = rig.http.post("/api/chat", json={"message": "oggi non chiudo Studio AI, riprogrammalo a giovedì",
                                              "history": []}).json()
    assert answer["proposal"]["kind"] == "postpone" and "da gio 12/11" in answer["reply"]
    assert any(t["function"]["name"] == "postpone_task" for t in chat.requests[0]["tools"])
    assert rig.deleted == [] and read_settings(rig.path).postponed == {}  # nothing before her yes
    done = rig.http.post("/api/confirm", json={"id": answer["proposal"]["id"]}).json()
    assert rig.deleted == ["blk-9"] and "tolti 1 blocchi" in done["message"]
    assert read_settings(rig.path).postponed == {"t-study": date(2026, 11, 12)}
    blocks = rig.http.get("/api/state").json()["blocks"]
    assert all(b["start"][:10] >= "2026-11-12" for b in blocks if b["task_id"] == "t-study")



def test_a_tired_day_in_her_diary_is_a_light_day_for_the_plan(tmp_path):
    """D2-126: "sono stanca" (energy 1–2) makes today a light day."""
    from mood import MoodLog

    rig, log = Rig(tmp_path), MoodLog()
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, mood_log=log))
    assert http.get("/api/state").json()["light_days"] == []
    log.set(NOW.date(), {"energy": 2})
    assert http.get("/api/state").json()["light_days"] == [NOW.date().isoformat()]
    log.set(NOW.date(), {"energy": 4})
    assert http.get("/api/state").json()["light_days"] == []


# --- D2-128: Sunday's plan of next week ------------------------------------------------

def test_on_sunday_evening_next_weeks_plan_goes_once_and_her_yes_writes_every_block(tmp_path):
    from models import Step

    sunday = datetime(2026, 12, 6, 18, 0, tzinfo=AMSTERDAM)
    g02 = Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=180,
               steps=[Step(text="Studio: MCP"), Step(text="Build: server")], goal="server MCP con test verdi")
    live = Live(lambda: [g02], lambda start, end: [], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: sunday)
    live.refresh("all")
    created, tg = [], FakeTelegram()
    app = create_app(live, lambda task_id: None, None, None, None, str(tmp_path / "s.json"), web_dir=None,
                     telegram=tg, create_block=lambda title, start, end, description: created.append(
                         (title, start, description)) or f"id-{len(created)}")
    http = TestClient(app)
    app.state.tick(sunday - timedelta(minutes=1))
    assert not any("settimana prossima" in text for text, _ in tg.sent)  # not before 18:00
    app.state.tick(sunday)
    plans = [(text, buttons) for text, buttons in tg.sent if text.startswith("Il piano della settimana prossima")]
    assert len(plans) == 1 and plans[0][1][0][0] == "Conferma tutto"
    assert "lunedì" in plans[0][0].casefold() or "lun" in plans[0][0].casefold()
    # Her 6 Dec: the whole week, Monday to Saturday, a day without blocks too.
    assert all(day in plans[0][0] for day in ("Lun 7/12", "Mar 8/12", "Gio 10/12", "Sab 12/12\nlibero"))
    app.state.tick(sunday + timedelta(minutes=20))
    assert sum(text.startswith("Il piano della settimana prossima") for text, _ in tg.sent) == 1  # once
    _post(http, {"callback_query": {"id": "q", "data": plans[0][1][0][1], "message": {"chat": {"id": 42}}}})
    assert [title for title, _, _ in created] == ["Betsy · G02 — Studio: MCP", "Betsy · G02 — Build: server"]
    assert all(start.date() >= date(2026, 12, 7) for _, start, _ in created)
    assert created[1][2] == "ID: G02\nFase: Build: server\nFatto quando: server MCP con test verdi"


def test_settimana_on_telegram_sends_the_coming_weeks_plan_at_once(tmp_path):
    """Her 6 Dec: the Sunday message on demand, after it was already sent once."""
    wednesday = datetime(2026, 12, 9, 11, 0, tzinfo=AMSTERDAM)
    g02 = Task(id="g02", title="Betsy · G02", status="Not Started", duration_minutes=3000)
    live = Live(lambda: [g02], lambda start, end: [], lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: wednesday)
    live.refresh("all")
    tg = FakeTelegram()
    app = create_app(live, lambda task_id: None, None, None, None, str(tmp_path / "s.json"), web_dir=None,
                     telegram=tg, create_block=lambda *a: "id")
    _post(TestClient(app), {"message": {"chat": {"id": 42}, "text": "/settimana"}})
    plans = [(text, buttons) for text, buttons in tg.sent if text.startswith("Il piano della settimana prossima")]
    assert len(plans) == 1 and plans[0][1][0][0] == "Conferma tutto"
    assert "Lun 14/12" in plans[0][0] and "Sab 19/12" in plans[0][0]  # the coming week, not this one


def test_the_page_never_gets_a_plan_made_on_an_old_calendar_read(tmp_path):
    """6 Dec: proposals were drawn over events she had moved in the night. The
    state re-reads the calendar when the last good read is older than 3 minutes."""
    clock = {"now": NOW}
    reads = []

    def fetch(start, end):
        reads.append(clock["now"])
        return []

    live = Live(lambda: [], fetch, lambda *a: {"ok": False, "reason": "x", "priority": None},
                clock=lambda: clock["now"])
    http = TestClient(create_app(live, lambda task_id: None, None, None, None, str(tmp_path / "s.json"), web_dir=None))
    http.get("/api/state")
    http.get("/api/state")
    assert len(reads) == 1  # read once, fresh enough the second time
    clock["now"] = NOW + timedelta(minutes=4)
    http.get("/api/state")
    assert len(reads) == 2


def test_the_cycle_survives_a_restart_that_wipes_the_settings_file(tmp_path):
    # Her 15 Dec: Render's free disk is wiped at every restart and the cycle was lost.
    import os

    rig, memory = Rig(tmp_path), FakeMemory()
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    cycle = {"start": "2026-12-01", "cycle_length": 29, "period_length": 5, "confirmed": True}
    assert http.put("/api/settings", json={"context": "", "cycle": cycle, "tickable_calendars": []}).status_code == 200
    assert not os.path.exists(rig.path)  # D2-150: nothing on Render's disk to lose
    restarted = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    assert restarted.get("/api/settings").json()["cycle"] == cycle


class SlowMemory:
    """Supabase that does not answer at first (Render waking up), then answers."""

    def __init__(self, kv=None, down=True):
        self.kv, self.down, self.fail_put = dict(kv or {}), down, False

    def get(self, key):
        if self.down:
            raise RuntimeError("memory could not be reached: timed out")
        return self.kv.get(key)

    def put(self, key, value):
        if self.down or self.fail_put:
            raise RuntimeError("memory answered HTTP 500")
        self.kv[key] = value


CYCLE = {"start": "2026-12-01", "cycle_length": 29, "period_length": 5, "confirmed": True}


def test_supabase_slow_at_start_never_erases_the_saved_cycle(tmp_path):
    # Her 16 Dec: the dates were lost again. A failed first read must not let a save of the
    # empty defaults overwrite the good copy; once Supabase answers, the cycle comes back.
    import json as js
    rig = Rig(tmp_path)
    memory = SlowMemory({"settings": js.dumps({"cycle": CYCLE})})
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    answer = http.put("/api/settings", json={"context": "x", "cycle": None, "tickable_calendars": []})
    assert answer.status_code == 503 and "Supabase" in answer.json()["detail"]
    assert js.loads(memory.kv["settings"])["cycle"] == CYCLE  # the good copy is untouched
    memory.down = False
    assert http.get("/api/settings").json()["cycle"] == CYCLE


def test_a_failed_supabase_write_is_told_and_the_old_copy_stays(tmp_path):
    rig, memory = Rig(tmp_path), SlowMemory(down=False)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    memory.fail_put = True
    answer = http.put("/api/settings", json={"context": "", "cycle": CYCLE, "tickable_calendars": []})
    assert answer.status_code == 502 and "non salvato su Supabase" in answer.json()["detail"]
    assert "settings" not in memory.kv


def test_the_supabase_copy_wins_over_an_old_file_and_saves_say_where(tmp_path):
    import json as js
    rig, memory = Rig(tmp_path), SlowMemory(down=False)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    saved = http.put("/api/settings", json={"context": "", "cycle": CYCLE, "tickable_calendars": []}).json()
    assert saved["stored"] == "supabase" and js.loads(memory.kv["settings"])["cycle"] == CYCLE
    newer = dict(CYCLE, start="2026-12-15")
    memory.kv["settings"] = js.dumps({"cycle": newer})  # the file on disk still has the old start
    restarted = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    assert restarted.get("/api/settings").json()["cycle"] == newer


def test_a_confirmed_start_goes_into_the_cycle_history_with_the_expected_date(tmp_path):
    # D2-147: "È iniziato oggi" and a confirmed date in Settings each add one cycle, kept in kv.
    rig, memory = Rig(tmp_path), FakeMemory()
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    expected = {"start": "2026-11-08", "cycle_length": 28, "period_length": 5, "confirmed": False}
    http.put("/api/settings", json={"context": "", "cycle": expected, "tickable_calendars": []})
    assert http.get("/api/cycle/history").json()["cycles"] == []  # only expected: not a real start yet
    http.post("/api/cycle/started")  # 10 Nov, two days after the expected 8 Nov
    http.post("/api/cycle/started")  # tapped twice: still one
    cycles = http.get("/api/cycle/history").json()["cycles"]
    assert [(c["start"], c["expected"], c["late_days"]) for c in cycles] == [("2026-11-10", "2026-11-08", 2)]
    settings = http.get("/api/settings").json()
    http.put("/api/settings", json={"context": "altro", "cycle": settings["cycle"], "tickable_calendars": []})
    assert len(http.get("/api/cycle/history").json()["cycles"]) == 1  # saving something else adds nothing
    restarted = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    assert restarted.get("/api/cycle/history").json()["cycles"][0]["start"] == "2026-11-10"


def test_past_cycles_typed_by_hand_their_end_and_a_mistake_removed(rig):
    assert rig.http.post("/api/cycle/history", json={"start": "2026-10-12", "end": "2026-10-16"}).status_code == 200
    rig.http.post("/api/cycle/history", json={"start": "2026-11-10"})
    table = rig.http.put("/api/cycle/history/2026-11-10/end", json={}).json()  # "Finito oggi"
    assert [(c["start"], c["end"], c["length"]) for c in table["cycles"]] == [
        ("2026-10-12", "2026-10-16", 29), ("2026-11-10", "2026-11-10", None)]
    assert table["averages"]["length"] == 29
    assert rig.http.post("/api/cycle/history", json={"start": "2026-11-20", "end": "2026-11-01"}).status_code == 422
    assert rig.http.put("/api/cycle/history/2026-01-01/end", json={"end": "2026-01-04"}).status_code == 404
    assert rig.http.delete("/api/cycle/history/2026-10-12").status_code == 200
    assert len(rig.http.get("/api/cycle/history").json()["cycles"]) == 1


def test_a_failed_history_write_is_told(tmp_path):
    rig, memory = Rig(tmp_path), SlowMemory(down=False)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    memory.fail_put = True
    answer = http.post("/api/cycle/history", json={"start": "2026-10-12"})
    assert answer.status_code == 502 and "storico" in answer.json()["detail"]


def test_a_broken_copy_in_the_memory_store_never_stops_dani(tmp_path):
    rig, memory = Rig(tmp_path), FakeMemory()
    memory.kv["settings"] = "not json"
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    assert http.get("/api/settings").json()["cycle"] is None


def test_with_supabase_the_settings_never_touch_the_server_disk(tmp_path):
    # D2-150, her 16 Dec: "tutti i dati devono stare su Supabase e non su Render".
    import json as js
    import os
    rig, memory = Rig(tmp_path), SlowMemory(down=False)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    assert http.put("/api/settings", json={"context": "", "cycle": CYCLE, "tickable_calendars": []}).status_code == 200
    assert not os.path.exists(rig.path)  # nothing written on Render
    assert js.loads(memory.kv["settings"])["cycle"] == CYCLE
    assert http.get("/api/settings").json()["cycle"] == CYCLE  # read back from RAM, the Supabase copy


def test_with_supabase_an_old_file_on_disk_is_never_read(tmp_path):
    rig, memory = Rig(tmp_path), SlowMemory(down=False)
    write_settings(UserSettings(context="old file"), rig.path)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    assert http.get("/api/settings").json()["context"] == ""


def test_saving_the_settings_page_keeps_rejected_and_postponed_tasks(tmp_path):
    # D2-150: the Settings page rebuilt the settings and reset what it does not show.
    import json as js
    rig, memory = Rig(tmp_path), SlowMemory(down=False)
    memory.kv["settings"] = js.dumps({"rejected_blocks": ["t1"], "postponed": {"t2": "2026-12-17"}})
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory))
    assert http.put("/api/settings", json={"context": "x", "cycle": None, "tickable_calendars": []}).status_code == 200
    kept = js.loads(memory.kv["settings"])
    assert kept["context"] == "x" and kept["rejected_blocks"] == ["t1"] and kept["postponed"] == {"t2": "2026-12-17"}


def test_the_refresh_loop_reads_the_settings_from_supabase(tmp_path):
    import json as js
    rig, memory = Rig(tmp_path), SlowMemory({"settings": js.dumps({"context": "from supabase"})}, down=False)
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, memory=memory)
    assert app.state.settings().context == "from supabase"


def test_the_goal_of_the_month_is_served(tmp_path):
    rig = Rig(tmp_path)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None))
    goal = http.get("/api/goal").json()["goal"]
    assert goal["goal"] and goal["month"].endswith("2027")


# --- D2-146: "ti è arrivato il ciclo?" with the evening check-in --------------------------


def _period_rig(tmp_path, cycle, memory=None, no_memory=False):
    rig, tg = Rig(tmp_path), FakeTelegram()
    memory = None if no_memory else memory if memory is not None else FakeMemory()
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg, memory=memory)
    http = TestClient(app)
    http.put("/api/settings", json={"context": "", "cycle": cycle, "tickable_calendars": []})
    return http, app, tg, memory


def _period_questions(tg):
    return [(text, buttons) for text, buttons in tg.sent if buttons and buttons[0][1] == "p:started"]


EVENING = NOW.replace(hour=21, minute=0, second=30)  # NOW is Tuesday 10 Nov


def test_no_period_question_before_the_expected_day(tmp_path):
    _, app, tg, _ = _period_rig(tmp_path, {"start": "2026-11-12", "cycle_length": 28, "period_length": 5, "confirmed": False})
    app.state.tick(EVENING)
    assert any("com'è andata" in text for text, _ in tg.sent)  # the evening check-in went out
    assert _period_questions(tg) == []


def test_on_the_expected_evening_the_question_goes_once_with_its_buttons(tmp_path):
    http, app, tg, memory = _period_rig(tmp_path, {"start": "2026-11-10", "cycle_length": 28, "period_length": 5, "confirmed": False})
    app.state.tick(EVENING)
    app.state.tick(EVENING + timedelta(minutes=5))
    asked = _period_questions(tg)
    assert len(asked) == 1 and asked[0][0].startswith("Oggi ti dovrebbe arrivare il ciclo")
    assert [label for label, _ in asked[0][1]] == ["È partito", "Non ancora"]
    restarted = create_app(Rig(tmp_path).live, list().append, None, None, None, str(tmp_path / "settings.json"),
                           web_dir=None, telegram=tg, memory=memory)
    restarted.state.tick(EVENING)  # a restart the same evening asks nothing again
    assert len(_period_questions(tg)) == 1


def test_after_non_ancora_she_is_asked_again_the_next_evening_with_the_days_late(tmp_path):
    http, app, tg, _ = _period_rig(tmp_path, {"start": "2026-11-09", "cycle_length": 28, "period_length": 5, "confirmed": False})
    app.state.tick(EVENING)
    assert "1 giorno di ritardo" in _period_questions(tg)[-1][0]
    _post(http, {"callback_query": {"id": "q", "data": "p:not_yet", "message": {"chat": {"id": 42}}}})
    assert tg.answers[-1] == "Ok, te lo richiedo domani sera."
    app.state.tick(EVENING + timedelta(days=1))
    assert len(_period_questions(tg)) == 2 and "2 giorni di ritardo" in _period_questions(tg)[-1][0]


def test_e_partito_confirms_the_start_fills_the_history_and_the_questions_stop(tmp_path):
    http, app, tg, _ = _period_rig(tmp_path, {"start": "2026-11-08", "cycle_length": 28, "period_length": 5, "confirmed": False})
    app.state.tick(EVENING)
    _post(http, {"callback_query": {"id": "q", "data": "p:started", "message": {"chat": {"id": 42}}}})
    assert tg.answers[-1].startswith("Segnato: è iniziato oggi")
    cycle = http.get("/api/settings").json()["cycle"]
    assert (cycle["start"], cycle["confirmed"]) == ("2026-11-10", True)
    history = http.get("/api/cycle/history").json()["cycles"]
    assert [(c["start"], c["expected"], c["late_days"]) for c in history] == [("2026-11-10", "2026-11-08", 2)]
    app.state.tick(EVENING + timedelta(days=1))
    assert len(_period_questions(tg)) == 1


def test_the_history_averages_become_the_lengths_in_settings(tmp_path):
    # Her 16 Dec: the average of her real cycles replaces the length she typed.
    http, _, _, _ = _period_rig(tmp_path, {"start": "2026-11-08", "cycle_length": 28, "period_length": 5, "confirmed": False})
    http.post("/api/cycle/history", json={"start": "2026-08-01", "end": "2026-08-04"})
    http.post("/api/cycle/history", json={"start": "2026-08-31", "end": "2026-09-03"})
    answer = http.post("/api/cycle/history", json={"start": "2026-10-01", "end": "2026-10-04"}).json()
    assert answer["settings_lengths"] == {"cycle_length": 31, "period_length": 4}  # (30 + 31) / 2 = 30.5 → 31
    cycle = http.get("/api/settings").json()["cycle"]
    assert (cycle["cycle_length"], cycle["period_length"], cycle["start"]) == (31, 4, "2026-11-08")


def test_without_a_finished_cycle_the_settings_lengths_stay(tmp_path):
    http, _, _, _ = _period_rig(tmp_path, {"start": "2026-11-08", "cycle_length": 28, "period_length": 5, "confirmed": False})
    assert http.post("/api/cycle/history", json={"start": "2026-10-01"}).json()["settings_lengths"] == {}
    assert http.get("/api/settings").json()["cycle"]["cycle_length"] == 28


def test_without_supabase_the_question_still_goes_once_an_evening(tmp_path):
    _, app, tg, _ = _period_rig(tmp_path, {"start": "2026-11-10", "cycle_length": 28, "period_length": 5, "confirmed": False},
                                no_memory=True)
    app.state.tick(EVENING)
    app.state.tick(EVENING - timedelta(minutes=1))  # the clock steps back: the evening is due again
    app.state.tick(EVENING)
    assert sum("com'è andata" in text for text, _ in tg.sent) == 2  # the check-in went twice...
    assert len(_period_questions(tg)) == 1  # ...the question once


def test_e_partito_brings_the_new_average_into_settings(tmp_path):
    http, _, _, _ = _period_rig(tmp_path, {"start": "2026-11-08", "cycle_length": 28, "period_length": 5, "confirmed": False})
    http.post("/api/cycle/history", json={"start": "2026-10-08", "end": "2026-10-12"})
    _post(http, {"callback_query": {"id": "q", "data": "p:started", "message": {"chat": {"id": 42}}}})
    assert http.get("/api/settings").json()["cycle"]["cycle_length"] == 33  # 8 Oct → 10 Nov


# --- D2-151: her two pages in Supabase, edited in Settings ----------------------------
def page_app(tmp_path, memory):
    import supabase_stores as own
    from context import LifeContext

    rig = Rig(tmp_path)
    life = LifeContext(lambda: own.read_page(memory, "life"))
    character = LifeContext(lambda: own.read_page(memory, "character"))
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, life=life,
                     character=character, own_pages=lambda name, text: own.write_page(memory, name, text))
    return TestClient(app), life


def test_her_life_page_is_saved_in_supabase_and_read_by_dani_at_once(tmp_path):
    memory = SlowMemory(down=False)
    http, life = page_app(tmp_path, memory)
    answer = http.put("/api/pages/life", json={"text": "Niente studio la domenica."})
    assert answer.status_code == 200 and answer.json() == {"name": "life", "chars": 26, "stored": "supabase"}
    assert memory.kv["page:life"] == "Niente studio la domenica."
    assert life.current() == "Niente studio la domenica."  # in the next prompt, not at the next refresh
    assert http.get("/api/pages").json()["life"] == "Niente studio la domenica."
    assert http.get("/api/state").json()["life_context"]["stored"] == "supabase"


def test_a_page_save_that_supabase_refuses_is_told(tmp_path):
    memory = SlowMemory(down=False)
    http, _ = page_app(tmp_path, memory)
    memory.fail_put = True
    answer = http.put("/api/pages/character", json={"text": "Dani è diretta."})
    assert answer.status_code == 502 and "Supabase" in answer.json()["detail"]


def test_an_unknown_page_is_refused(tmp_path):
    http, _ = page_app(tmp_path, SlowMemory(down=False))
    assert http.put("/api/pages/other", json={"text": "x"}).status_code == 422


def test_without_supabase_the_pages_endpoint_says_they_are_in_notion(tmp_path):
    rig = Rig(tmp_path)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None))
    assert http.get("/api/pages").status_code == 404
