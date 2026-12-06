"""Server paths the main tests do not reach: refusals, missing channels, failures.

Every test pins one behaviour: what Giulia sees when something is missing or
fails, and that nothing is written when it should not be.
"""

import json

import pytest
from datetime import timedelta
from types import SimpleNamespace

from fastapi.testclient import TestClient

from models import Event, Task
from server import create_app
from test_server import NOW, FakeChat, FakeMemory, FakeTelegram, Rig, _caller, _post, _signed


def app_with(tmp_path, **extra):
    rig = Rig(tmp_path)
    chat = extra.pop("chat", None)
    pin = extra.pop("pin", None)
    voice = extra.pop("voice", None)
    return rig, TestClient(create_app(rig.live, rig.done.append, chat, voice, pin, rig.path, web_dir=None, **extra))


class Raising:
    """A model client whose call raises the given error."""

    def __init__(self, failure):
        self.chat = SimpleNamespace(completions=SimpleNamespace(create=self._create))
        self.failure = failure

    def _create(self, **kwargs):
        raise self.failure


def test_a_mail_or_fitbit_failure_leaves_the_briefing_working(tmp_path):
    def broken_mail(since):
        raise RuntimeError("Gmail refused the login")

    class BrokenFitbit:
        def read_day(self, day):
            raise RuntimeError("Fitbit is not connected yet")

    _, http = app_with(tmp_path, mail=broken_mail, fitbit=BrokenFitbit())
    note = http.get("/api/briefing").json()
    text = note["text"]
    assert "Gmail" not in text and "Fitbit" not in text and note["title"].startswith("Buongiorno Giulia")


def test_a_fitbit_night_without_sleep_or_efficiency_is_never_invented(tmp_path):
    class Empty:
        def read_day(self, day):
            return {"sleep_hours": 7.5, "sleep_efficiency": None, "steps": None, "resting_hr": None}

    chat = FakeChat("ok")
    _, http = app_with(tmp_path, chat=chat, fitbit=Empty())
    http.post("/api/chat", json={"message": "ciao", "history": []})
    system = chat.seen["messages"][0]["content"]
    assert "Fitbit, last night: 7.5 h asleep." in system and "efficiency" not in system and "short night" not in system


def test_a_calendar_failure_in_the_forecast_is_reported_not_raised(tmp_path):
    rig, http = app_with(tmp_path)
    rig.live.tasks = [Task(id="a", title="A", status="Not Started", deadline=NOW.date() + timedelta(days=3))]

    def down(start, end):
        raise RuntimeError("calendar down")

    rig.live.fetch_events = down
    assert http.get("/api/forecast").json()["error"] == "calendar down"


def test_a_broken_settings_file_is_a_clear_500(tmp_path):
    rig, http = app_with(tmp_path)
    open(rig.path, "w").write("{not json")
    assert http.get("/api/settings").status_code == 500


def test_model_failures_are_502_with_a_short_reason(tmp_path):
    _, http = app_with(tmp_path, chat=Raising(ValueError("empty answer")), memory=FakeMemory())
    assert http.post("/api/chat", json={"message": "x", "history": []}).json()["detail"] == "empty answer"
    _, http = app_with(tmp_path, chat=Raising(ConnectionError("down")), memory=FakeMemory())
    assert "ConnectionError" in http.post("/api/chat", json={"message": "x", "history": []}).json()["detail"]


def test_a_mood_from_the_chat_that_cannot_be_saved_says_so(tmp_path):
    from mood import MoodLog
    from test_chat import ScriptedChat

    class Down(MoodLog):
        def set(self, day, mood):
            raise RuntimeError("Notion down")

    chat = ScriptedChat([("", [("record_mood", '{"energy": 9}')])])
    _, http = app_with(tmp_path, chat=chat, mood_log=MoodLog())
    assert http.post("/api/chat", json={"message": "x", "history": []}).json()["reply"].startswith("Non ho capito come stai")
    chat = ScriptedChat([("", [("record_mood", '{"energy": 3}')])])
    _, http = app_with(tmp_path, chat=chat, mood_log=Down())
    assert "Non riesco a salvare nel diario" in http.post("/api/chat", json={"message": "x", "history": []}).json()["reply"]


def test_a_plan_whose_calendar_cannot_be_read_writes_nothing(tmp_path):
    from test_chat import ScriptedChat

    plan = json.dumps({"reasoning": "Chief, prima Betsy.", "blocks": [{"title": "A", "start": "2026-12-01T10:00", "end": "2026-12-01T11:00"}]})
    created = []
    rig, http = app_with(tmp_path, chat=ScriptedChat([("Ecco.", [("propose_plan", plan)])]),
                         create_block=lambda *a: created.append(a) or "x")

    def down(start, end):
        raise RuntimeError("calendar down")

    rig.live.fetch_events = down
    body = http.post("/api/chat", json={"message": "pianifica", "history": []}).json()
    assert "Non riesco a leggere il calendario" in body["reply"] and created == []


def test_a_clean_plan_has_no_warning_sentence(tmp_path):
    from test_chat import ScriptedChat

    plan = json.dumps({"reasoning": "Chief, prima Betsy.", "blocks": [{"title": "A", "start": "2026-12-01T10:00", "end": "2026-12-01T11:00"}]})
    rig, http = app_with(tmp_path, chat=ScriptedChat([("", [("propose_plan", plan)])]), create_block=lambda *a: "x")
    rig.live.fetch_events = lambda s, e: []
    reply = http.post("/api/chat", json={"message": "pianifica", "history": []}).json()["reply"]
    assert reply == "Chief, prima Betsy.\n\n✅ Tranquilla, riesci a fare tutto.\n\nMar 1/12\n10:00–11:00 🆕 A"


def test_failed_scheduling_and_failed_wake_pushes_are_counted_not_raised(tmp_path):
    def flaky(title, text, at=None, priority=None, link=None):
        if at is not None:
            raise RuntimeError("ntfy down")

    rig, http = app_with(tmp_path, send_note=flaky)
    rig.live.events = [Event(calendar="personale", title="Dentista", start=NOW + timedelta(hours=2),
                             end=NOW + timedelta(hours=3))]
    body = http.post("/api/briefing/send").json()
    assert body["scheduled"] == 0 and body["not_scheduled"] >= 1
    assert http.post("/api/wake", json={"event": "snoozed"}).json()["sent"] == 1  # only the immediate one


def test_wake_without_any_channel_is_refused(tmp_path):
    _, http = app_with(tmp_path)
    assert http.post("/api/wake", json={"event": "snoozed"}).status_code == 503


def test_mood_and_focus_endpoints_without_a_store_or_with_a_failing_one(tmp_path):
    from focus import WeekFocus
    from mood import MoodLog

    _, http = app_with(tmp_path)
    assert http.get("/api/mood").json() == {"enabled": False}
    assert http.put("/api/mood", json={"energy": 3}).status_code == 503
    assert http.put("/api/focus", json={"week": "2026-11-09", "text": "x"}).status_code == 503

    class DownMood(MoodLog):
        def set(self, day, mood):
            raise RuntimeError("Notion down")

    class DownFocus(WeekFocus):
        def set(self, monday, text):
            raise RuntimeError("Notion down")

    _, http = app_with(tmp_path, mood_log=DownMood(), week_focus=DownFocus())
    assert http.put("/api/mood", json={"energy": 3}).status_code == 502
    assert http.put("/api/focus", json={"week": "2026-11-09", "text": "x"}).status_code == 502


def test_confirming_an_unknown_proposal_is_404(tmp_path):
    _, http = app_with(tmp_path)
    assert http.post("/api/confirm", json={"id": "never-proposed"}).status_code == 404


def test_whisper_errors(tmp_path):
    from test_chat import FakeWhisper

    _, http = app_with(tmp_path, voice=FakeWhisper(""))
    assert http.post("/api/transcribe", content=b"audio").status_code == 422
    broken = SimpleNamespace(audio=SimpleNamespace(transcriptions=SimpleNamespace(create=lambda **k: (_ for _ in ()).throw(OSError("x")))))
    _, http = app_with(tmp_path, voice=broken)
    assert "Whisper non disponibile" in http.post("/api/transcribe", content=b"audio").json()["detail"]


def test_a_failed_wake_call_and_the_last_message_after_ten_calls(tmp_path):
    from wake_call import MAX_CALLS

    sent = []
    caller = _caller([])

    def refuse(url):
        raise RuntimeError("Twilio answered HTTP 401")

    caller["call"] = refuse
    rig = Rig(tmp_path)
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, caller=caller,
                     send_note=lambda title, text, at=None, priority=None, link=None: sent.append(title))
    morning = NOW.replace(hour=6, minute=45)
    for minute in range(0, MAX_CALLS * 3 + 1):
        app.state.tick(morning + timedelta(minutes=minute))
    assert sent == ["Ti ho chiamata 10 volte"]


def test_the_phone_call_asks_a_question_when_none_is_open_then_wrong_and_again(tmp_path):
    rig = Rig(tmp_path)
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, caller=_caller([]))
    http = TestClient(app)
    assert "Quanto fa" in _signed(http, "/twilio/tw1/voice", {"CallSid": "C"}).text
    wrong = _signed(http, "/twilio/tw1/answer", {"CallSid": "C", "Digits": "1"}).text
    assert "sbagliato" in wrong
    _signed(http, "/twilio/tw1/answer", {"CallSid": "C", "Digits": "1"})
    assert "Ti richiamo" in _signed(http, "/twilio/tw1/answer", {"CallSid": "C", "Digits": "1"}).text


def test_telegram_cards_for_a_move_and_a_failing_chat(tmp_path):
    from test_chat import ScriptedChat

    tg = FakeTelegram()
    move = json.dumps({"event": "e1", "new_start": "2026-11-12T16:00"})
    rig, http = app_with(tmp_path, chat=ScriptedChat([("", [("propose_move", move)])]), telegram=tg,
                         move_event=lambda *a: None)
    http.put("/api/settings", json={"tickable_calendars": ["studio", "personale", "lavoro", "Università"]})
    _post(http, {"message": {"chat": {"id": 42}, "text": "sposta"}})
    assert any("→" in text for text, _ in tg.sent) or any("Non posso" in text for text, _ in tg.sent)
    tg2 = FakeTelegram()
    _, http = app_with(tmp_path, chat=Raising(ValueError("empty answer")), telegram=tg2)
    _post(http, {"message": {"chat": {"id": 42}, "text": "ciao"}})
    assert tg2.sent[-1][0].startswith("Non riesco a risponderti")


def test_telegram_ignores_stickers_answers_start_and_handles_voice_problems(tmp_path):
    from test_chat import FakeWhisper

    tg = FakeTelegram()
    _, http = app_with(tmp_path, chat=FakeChat("ok"), telegram=tg)
    _post(http, {"message": {"chat": {"id": 42}, "sticker": {}}})
    assert tg.sent == []
    _post(http, {"message": {"chat": {"id": 42}, "text": "/start"}})
    assert tg.sent[-1][0].startswith("Eccomi, July")
    _post(http, {"message": {"chat": {"id": 42}, "voice": {"file_id": "v"}}})
    assert "OPENAI_API_KEY" in tg.sent[-1][0]
    tg2 = FakeTelegram()
    _, http = app_with(tmp_path, chat=FakeChat("ok"), telegram=tg2, voice=FakeWhisper(""))
    _post(http, {"message": {"chat": {"id": 42}, "voice": {"file_id": "v"}}})
    assert tg2.sent[-1][0].startswith("Non ho capito il vocale")


def test_telegram_buttons_reject_confirm_errors_and_done(tmp_path):
    tg, memory = FakeTelegram(), FakeMemory()
    _, http = app_with(tmp_path, telegram=tg, memory=memory)
    _post(http, {"callback_query": {"id": "q", "data": "r:none", "message": {"chat": {"id": 42}}}})
    assert tg.answers[-1] == "Rifiutata: non ho scritto nulla."
    _post(http, {"callback_query": {"id": "q", "data": "c:none", "message": {"chat": {"id": 42}}}})
    assert tg.answers[-1].startswith("Non fatto")
    _post(http, {"callback_query": {"id": "q", "data": "e:3:done", "message": {"chat": {"id": 42}}}})
    assert memory.reacted == [(3, "done")] and tg.answers[-1].startswith("Segnato: fatto alle")
    _post(http, {"callback_query": {"id": "q", "data": "e:x:done", "message": {"chat": {"id": 42}}}})
    assert memory.reacted == [(3, "done")]  # a forged id records nothing


def test_a_telegram_send_failure_never_stops_the_clock(tmp_path):
    tg = FakeTelegram()

    def down(text, buttons=None):
        raise RuntimeError("Telegram could not be reached")

    tg["send"] = down
    rig = Rig(tmp_path)
    rig.live.events = [Event(calendar="personale", title="Dentista", start=NOW + timedelta(minutes=30),
                             end=NOW + timedelta(hours=1))]
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, telegram=tg)
    TestClient(app).post("/api/wake", json={"event": "snoozed"})  # queues follow-ups through telegram_note
    sent = sum(app.state.tick(NOW + timedelta(minutes=m)) for m in range(1, 30))
    assert sent >= 1  # counted even though every send failed


def test_fitbit_endpoints_when_not_configured_or_failing(tmp_path):
    _, http = app_with(tmp_path)
    assert http.get("/fitbit/connect").status_code == 503
    assert http.get("/api/memory/summary").json() == {"enabled": False}

    class Failing:
        client_id, redirect_uri = "C", "https://dani/fitbit/callback"

        def connect(self, code, redirect_uri):
            raise RuntimeError("Fitbit refused the token request (HTTP 400)")

    _, http = app_with(tmp_path, fitbit=Failing())
    state = http.get("/fitbit/connect", follow_redirects=False).headers["location"].split("state=")[1].split("&")[0]
    assert http.get(f"/fitbit/callback?code=C&state={state}").status_code == 502


def test_mail_is_read_once_per_ten_minutes(tmp_path):
    reads = []
    _, http = app_with(tmp_path, mail=lambda since: reads.append(since) or [])
    http.get("/api/state")
    http.get("/api/state")
    assert len(reads) == 1  # the Home reads the mail (D2-078: the morning message no longer does)


def test_get_mood_with_a_diary(tmp_path):
    from mood import MoodLog
    _, http = app_with(tmp_path, mood_log=MoodLog())
    assert http.get("/api/mood").json()["enabled"] is True


def test_the_last_message_after_ten_calls_may_fail_without_stopping_dani(tmp_path):
    from wake_call import MAX_CALLS

    def down(title, text, at=None, priority=None, link=None):
        raise RuntimeError("Telegram down")

    rig = Rig(tmp_path)
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, caller=_caller([]), send_note=down)
    morning = NOW.replace(hour=6, minute=45)
    for minute in range(MAX_CALLS * 3 + 1):
        app.state.tick(morning + timedelta(minutes=minute))  # no exception escapes


def test_solving_the_call_records_awake_in_the_memory(tmp_path):
    memory = FakeMemory()
    rig = Rig(tmp_path)
    morning_time = NOW.replace(hour=6, minute=45)
    rig.live.clock = lambda: morning_time
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None, caller=_caller([]), memory=memory)
    http = TestClient(app)
    app.state.tick(morning_time)
    question = _signed(http, "/twilio/tw1/voice", {"CallSid": "C"}).text
    a, b = question.split("Quanto fa ")[1].split("?")[0].split(" per ")
    _signed(http, "/twilio/tw1/answer", {"CallSid": "C", "Digits": str(int(a) * int(b))})
    assert memory.reacted == [(1, "awake")] and memory.events[0][0] == "wake_call"


def test_a_move_card_on_telegram_shows_the_new_time(tmp_path):
    from test_chat import ScriptedChat

    tg = FakeTelegram()
    rig = Rig(tmp_path)
    events = rig.http.get("/api/state").json()["events"]
    ref = f"e{next(n for n, e in enumerate(events, 1) if not e['all_day'])}"
    chat = ScriptedChat([("", [("propose_move", json.dumps({"event": ref, "new_start": "2026-11-12T19:00"}))])])
    http = TestClient(create_app(rig.live, rig.done.append, chat, None, None, rig.path, web_dir=None,
                                 telegram=tg, move_event=lambda *a: None))
    http.put("/api/settings", json={"tickable_calendars": sorted({e["calendar"] for e in events})})
    _post(http, {"message": {"chat": {"id": 42}, "text": "sposta"}})
    card, buttons = tg.sent[-1]
    assert "→ 12/11 19:00" in card and buttons[0][0] == "Conferma"


def test_a_plan_on_telegram_comes_as_one_message_with_one_yes(tmp_path):
    from test_chat import ScriptedChat

    tg = FakeTelegram()
    created = []
    plan = json.dumps({"reasoning": "Chief, prima Betsy.", "blocks": [{"title": "Betsy", "start": "2026-12-01T10:00", "end": "2026-12-01T12:00"},
                                  {"title": "Lettura", "start": "2026-12-01T14:00", "end": "2026-12-01T15:00"}]})
    rig, http = app_with(tmp_path, telegram=tg, create_block=lambda *a: created.append(a[0]) or f"id-{len(created)}",
                         chat=ScriptedChat([("Ecco.", [("propose_plan", plan)])]))
    rig.live.fetch_events = lambda s, e: []
    before = len(tg.sent)
    _post(http, {"message": {"chat": {"id": 42}, "text": "pianifica martedì"}})
    assert len(tg.sent) == before + 1  # one message, not one card per block
    text, buttons = tg.sent[-1]
    assert "10:00–12:00 🆕 Betsy\n14:00–15:00 🆕 Lettura" in text
    assert [b[0] for b in buttons] == ["Conferma tutto", "Cambia qualcosa"]
    _post(http, {"callback_query": {"id": "cb", "data": buttons[0][1], "message": {"chat": {"id": 42}}}})
    assert created == ["Betsy", "Lettura"] and tg.sent[-1][0].startswith("Fatto: 2 blocchi nel calendario")


def test_cambia_qualcosa_drops_the_plan_and_asks_what_to_change(tmp_path):
    from test_chat import ScriptedChat

    tg = FakeTelegram()
    created = []
    plan = json.dumps({"reasoning": "Chief, prima Betsy.", "blocks": [{"title": "Betsy", "start": "2026-12-01T10:00", "end": "2026-12-01T12:00"}]})
    rig, http = app_with(tmp_path, telegram=tg, create_block=lambda *a: created.append(a) or "x",
                         chat=ScriptedChat([("", [("propose_plan", plan)])]))
    rig.live.fetch_events = lambda s, e: []
    _post(http, {"message": {"chat": {"id": 42}, "text": "pianifica"}})
    change = tg.sent[-1][1][1][1]
    _post(http, {"callback_query": {"id": "cb", "data": change, "message": {"chat": {"id": 42}}}})
    assert tg.sent[-1][0].startswith("Dimmi cosa cambiare")
    assert http.post("/api/confirm", json={"id": change[2:]}).status_code == 404 and created == []


def test_a_failed_write_keeps_only_the_blocks_not_created_yet(tmp_path):
    from test_chat import ScriptedChat

    created = []

    def create(title, start, end, description=""):
        if title == "B" and len(created) == 1:
            raise RuntimeError("Google down")
        created.append(title)
        return title

    plan = json.dumps({"reasoning": "Chief, prima Betsy.", "blocks": [{"title": t, "start": f"2026-12-01T{h}:00", "end": f"2026-12-01T{h}:30"}
                                  for t, h in (("A", 10), ("B", 11), ("C", 12))]})
    rig, http = app_with(tmp_path, chat=ScriptedChat([("", [("propose_plan", plan)])]), create_block=create)
    rig.live.fetch_events = lambda s, e: []
    plan_id = http.post("/api/chat", json={"message": "pianifica", "history": []}).json()["plan"]["id"]
    failed = http.post("/api/confirm", json={"id": plan_id})
    assert failed.status_code == 502 and "creati 1 blocchi su 3" in failed.json()["detail"]
    created.append("-")  # Google is back
    assert http.post("/api/confirm", json={"id": plan_id}).json()["created"] == 2
    assert created == ["A", "-", "B", "C"]  # A is not created twice


def test_the_home_shows_the_last_mail_in_amsterdam_time_and_gmail_status(tmp_path):
    messages = [{"from_name": "Olga", "from": "o@fontys.nl", "subject": "Feedback", "date": "2026-11-26T13:05:00+00:00",
                 "box": "scuola", "newsletter": False, "snippet": "..."}]
    reads = []
    _, http = app_with(tmp_path, mail=lambda since: reads.append(since) or messages)
    state = http.get("/api/state").json()
    assert state["mail"]["on"] is True
    assert state["mail"]["messages"] == [{"from_name": "Olga", "subject": "Feedback", "box": "scuola",
                                          "newsletter": False, "date": "2026-11-26T14:05+01:00", "why": "scuola"}]
    assert state["sources"]["gmail"]["ok"] is True
    http.post("/api/refresh", json={"source": "gmail"})  # "Aggiorna" reads again at once
    assert len(reads) == 2


def test_a_gmail_failure_is_shown_in_the_sources_not_hidden(tmp_path):
    def broken(since):
        raise RuntimeError("Gmail refused the login or the search: error")

    state = app_with(tmp_path, mail=broken)[1].get("/api/state").json()
    assert state["sources"]["gmail"] == {"ok": False, "at": state["sources"]["gmail"]["at"],
                                         "error": "Gmail refused the login or the search: error"}
    assert state["mail"]["messages"] == []


def test_without_gmail_the_home_says_it_is_not_connected(tmp_path):
    _, http = app_with(tmp_path)
    assert http.get("/api/state").json()["mail"] == {"on": False, "messages": []}
    assert http.post("/api/refresh", json={"source": "gmail"}).status_code == 409


# --- D2-120: "parcheggia: X" -------------------------------------------------------

def test_parcheggia_is_a_preview_then_her_yes_parks_the_idea_once(tmp_path):
    parked = []
    chat = FakeChat("the model is not asked")
    rig, http = app_with(tmp_path, chat=chat, park_idea=lambda idea: parked.append(idea) or "page-1",
                         create_block=lambda *a: "never", create_task=lambda *a: "never")
    answer = http.post("/api/chat", json={"message": "Parcheggia:  imparare  il violino ", "history": []}).json()
    assert answer["proposal"]["kind"] == "park" and answer["proposal"]["title"] == "imparare il violino"
    assert "non va in calendario né fra i task" in answer["reply"]
    assert parked == []  # nothing written before her yes
    done = http.post("/api/confirm", json={"id": answer["proposal"]["id"]}).json()
    assert done["ok"] and parked == ["imparare il violino"]
    assert http.post("/api/confirm", json={"id": answer["proposal"]["id"]}).status_code == 404
    assert parked == ["imparare il violino"]


def test_a_failed_park_is_said_and_other_messages_go_to_the_model(tmp_path):
    def broken(idea):
        raise RuntimeError("Notion did not confirm the parked idea")

    _, http = app_with(tmp_path, chat=FakeChat("Ciao July."), park_idea=broken)
    proposal = http.post("/api/chat", json={"message": "parcheggia: un podcast", "history": []}).json()["proposal"]
    failed = http.post("/api/confirm", json={"id": proposal["id"]})
    assert failed.status_code == 502 and "did not confirm" in failed.json()["detail"]
    other = http.post("/api/chat", json={"message": "parcheggiare la macchina dove?", "history": []}).json()
    assert other["reply"] == "Ciao July." and "proposal" not in other


def test_parcheggia_on_telegram_has_conferma_and_parks_on_the_button(tmp_path):
    parked, tg = [], FakeTelegram()
    _, http = app_with(tmp_path, chat=FakeChat("x"), telegram=tg, park_idea=lambda idea: parked.append(idea))
    _post(http, {"message": {"chat": {"id": 42}, "text": "parcheggia: corso di ceramica"}})
    card, buttons = tg.sent[-1]
    assert card == "corso di ceramica" and buttons[0][0] == "Conferma"
    _post(http, {"callback_query": {"id": "q", "data": buttons[0][1], "message": {"chat": {"id": 42}}}})
    assert parked == ["corso di ceramica"] and tg.sent[-1][0].startswith("Parcheggiata in Parcheggio idee")


def test_one_failed_round_does_not_stop_the_background_loop():
    # Review 6 Dec: an unexpected error used to end the thread, and every reminder with it.
    from server import refresh_forever

    class Stop(BaseException):
        pass

    rounds = []

    class FakeLive:
        def refresh(self, source):
            rounds.append(source)

    def after():
        if len(rounds) == 1:
            raise TimeoutError("the network was slow")

    naps = []

    def sleep(seconds):
        naps.append(seconds)
        if len(naps) == 2:
            raise Stop()

    with pytest.raises(Stop):
        refresh_forever(FakeLive(), "unused", sleep=sleep, seconds=60, after=after)
    assert rounds == ["all", "all"] and naps == [60, 60]


def test_same_secret_accepts_only_the_exact_secret():
    from server import same_secret
    assert same_secret("1234", "1234")
    assert not same_secret("1235", "1234") and not same_secret("", "1234") and not same_secret(None, "1234")
    assert not same_secret("pìn", "pin")  # non-ASCII is compared too, never a crash
