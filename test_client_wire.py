"""D2-130: what goes on the wire, for every client.

Mutation testing showed that the tests never looked at three things: the
timeout (without it a silent service holds Dani forever, the D2-129 bug), the
credentials each request carries, and the method. Fitbit's rotating token is
here too: if the new one is not saved, Fitbit is disconnected for good.
"""

import base64
import json
from datetime import date, datetime, timezone

import pytest


class Answer:
    status = 200

    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def recorder(body=b"{}"):
    seen = []

    def opener(req, timeout=None):
        if isinstance(req, str):
            seen.append({"url": req, "timeout": timeout})
        else:
            seen.append({"url": req.full_url, "timeout": timeout, "method": req.get_method(), "data": req.data,
                         "headers": {k.lower(): v for k, v in req.header_items()}})
        return Answer(body(req) if callable(body) else body)
    return seen, opener


# --- every client gives the network a time limit ---------------------------------------------

def _calls():
    import fitbit_client
    import gcal_client
    import ical_client
    import memory_store
    import notify
    import telegram_client
    import twilio_client
    return {
        "ntfy": lambda o: notify.send_ntfy("topic", "t", "x", opener=o),
        "ical": lambda o: ical_client.fetch_bytes("https://x/basic.ics", opener=o),
        "google calendar": lambda o: gcal_client.send("GET", "https://x", "tok", opener=o),
        "telegram": lambda o: telegram_client.call("T", "getMe", opener=o),
        "twilio": lambda o: twilio_client.start_call("AC1", "secret", "+1", "+2", "https://u", opener=o),
        "memory": lambda o: memory_store.send("GET", "https://m", {}, opener=o),
        "fitbit token": lambda o: fitbit_client.refresh("id", "secret", "old", opener=o),
        "fitbit read": lambda o: fitbit_client.day_summary("acc", date(2026, 12, 7), opener=o),
    }


@pytest.mark.parametrize("name", list(_calls()))
def test_every_request_has_a_time_limit(name):
    body = b'{"ok": true, "result": {}, "access_token": "a", "refresh_token": "r"}'
    seen, opener = recorder(body)
    _calls()[name](opener)
    assert seen and all(isinstance(call["timeout"], (int, float)) for call in seen), name


# --- credentials, methods and addresses ------------------------------------------------------

def test_twilio_and_fitbit_send_their_keys_as_basic_auth():
    import fitbit_client
    import twilio_client
    seen, opener = recorder(b'{"sid": "CA1"}')
    assert twilio_client.start_call("AC1", "secret", "+1", "+2", "https://u", opener=opener) == "CA1"
    assert seen[0]["headers"]["authorization"] == "Basic " + base64.b64encode(b"AC1:secret").decode()
    seen, opener = recorder(b'{"access_token": "a", "refresh_token": "r"}')
    fitbit_client.exchange_code("id", "sec", "code1", "https://back", opener=opener)
    assert seen[0]["headers"]["authorization"] == "Basic " + base64.b64encode(b"id:sec").decode()
    assert b"code=code1" in seen[0]["data"] and b"redirect_uri=https%3A%2F%2Fback" in seen[0]["data"]


class Store:
    def __init__(self, token=None):
        self.values = {} if token is None else {"fitbit_refresh_token": token}

    def get(self, key):
        return self.values.get(key)

    def put(self, key, value):
        self.values[key] = value


def test_fitbit_saves_the_new_refresh_token_and_reads_with_the_new_access_token():
    import fitbit_client

    def answer(req):
        if req.full_url == fitbit_client.TOKEN_URL:
            return b'{"access_token": "new-access", "refresh_token": "new-refresh"}'
        return b'{"summary": {"totalMinutesAsleep": 455, "steps": 9000}, "sleep": []}'

    seen, opener = recorder(answer)
    store = Store()
    fitbit = fitbit_client.Fitbit("id", "sec", store, opener=opener)
    assert fitbit.connected() is False
    fitbit.connect("code1", "https://back")
    assert store.values == {fitbit_client.TOKEN_KEY: "new-refresh"} and fitbit.connected() is True
    assert b"code=code1" in seen[0]["data"] and b"redirect_uri=https%3A%2F%2Fback" in seen[0]["data"]
    store.values[fitbit_client.TOKEN_KEY] = "old-refresh"
    day = fitbit.read_day(date(2026, 12, 7))
    assert store.values[fitbit_client.TOKEN_KEY] == "new-refresh"  # Fitbit rotates it: the old one is dead
    assert b"refresh_token=old-refresh" in seen[1]["data"]
    assert seen[1]["headers"]["authorization"] == "Basic " + base64.b64encode(b"id:sec").decode()
    assert {call["headers"]["authorization"] for call in seen[2:]} == {"Bearer new-access"}
    assert day["sleep_hours"] == 7.58 and day["steps"] == 9000


def test_telegram_puts_the_token_in_the_address_and_sends_each_method_its_payload():
    import telegram_client

    def answer(req):
        if "/file/" in req.full_url:
            return b"OGG"
        return b'{"ok": true, "result": {"file_path": "voice/1.ogg"}}'

    seen, opener = recorder(answer)
    telegram_client.answer_button("T1", "cb", "x" * 300, opener=opener)
    telegram_client.set_webhook("T1", "https://hook", "s", opener=opener)
    assert telegram_client.download_voice("T1", "f1", opener=opener) == b"OGG"
    urls = [call["url"] for call in seen]
    assert urls == [f"{telegram_client.API}/botT1/answerCallbackQuery", f"{telegram_client.API}/botT1/setWebhook",
                    f"{telegram_client.API}/botT1/getFile", f"{telegram_client.API}/file/botT1/voice/1.ogg"]
    payloads = [json.loads(call["data"]) for call in seen[:3]]
    assert payloads[0] == {"callback_query_id": "cb", "text": "x" * 200}
    assert payloads[1]["url"] == "https://hook" and payloads[1]["secret_token"] == "s"
    assert payloads[2] == {"file_id": "f1"}
    assert {call["method"] for call in seen[:3]} == {"POST"}
    assert all(isinstance(call["timeout"], (int, float)) for call in seen)


def test_google_calendar_calls_carry_the_token_and_their_method():
    import gcal_client
    from models import AMSTERDAM
    calls = []
    start, end = datetime(2026, 12, 7, 10, tzinfo=AMSTERDAM), datetime(2026, 12, 7, 11, tzinfo=AMSTERDAM)

    def http(method, url, token, body=None):
        calls.append((method, token))
        if method == "DELETE":
            return {}
        if method == "GET" and url.endswith("/e1"):
            return {"status": "cancelled"}
        return {"summary": "Studio", "items": [], "id": "e1",
                "start": {"dateTime": start.isoformat()}, "end": {"dateTime": end.isoformat()}}

    gcal_client.calendar_name("tok", "c", http=http)
    gcal_client.read_events("tok", "c", "Studio", date(2026, 12, 7), date(2026, 12, 8), http=http)
    gcal_client.delete_event("tok", "c", "e1", http=http)
    gcal_client.create_event("tok", "c", "Studio", start, end, http=http)
    gcal_client.move_event("tok", "c", "e1", start, end, http=http)
    assert calls == [("GET", "tok"), ("GET", "tok"), ("DELETE", "tok"), ("GET", "tok"), ("POST", "tok"),
                     ("PATCH", "tok")]


def test_memory_patches_a_reaction_and_every_table_call_carries_the_key():
    from memory_store import Memory, send
    seen, opener = recorder(b"")
    send("PATCH", "https://m", {"apikey": "k"}, {"a": 1}, opener=opener)
    assert seen[0]["method"] == "PATCH"
    calls = []

    def http(method, url, headers, body=None):
        calls.append((method, url.split("/rest/v1/")[1].split("?")[0], headers.get("apikey")))
        return [{"id": 1, "role": "user", "content": "x"}]

    memory = Memory("https://m", "sb_key", http=http)
    memory.recent_messages("web")
    memory.log_event("nudge")
    memory.react(1, "done", datetime(2026, 12, 7, tzinfo=timezone.utc))
    memory.put_measure(date(2026, 12, 7), "steps", 9000, "fitbit")
    assert calls == [("GET", "conversations", "sb_key"), ("POST", "events", "sb_key"),
                     ("PATCH", "events", "sb_key"), ("POST", "measures", "sb_key")]


def test_ntfy_posts_to_the_server_without_a_double_slash():
    import notify
    seen, opener = recorder()
    notify.send_ntfy("topic", "t", "x", server="https://ntfy.example/", opener=opener)
    assert seen[0]["url"] == "https://ntfy.example/topic" and seen[0]["method"] == "POST"


# --- iCal: floating times, the window and the first failure --------------------------------

def test_ical_reads_a_floating_time_as_amsterdam_and_keeps_an_aware_one():
    from ical_client import _to_amsterdam
    from models import AMSTERDAM
    assert _to_amsterdam(datetime(2026, 12, 7, 10, 0)) == datetime(2026, 12, 7, 10, 0, tzinfo=AMSTERDAM)
    assert _to_amsterdam(datetime(2026, 12, 7, 9, 0, tzinfo=timezone.utc)).hour == 10


ICS = b"""BEGIN:VCALENDAR
VERSION:2.0
X-WR-CALNAME:Uni
BEGIN:VEVENT
DTSTART:20261207T230000Z
DTEND:20261207T233000Z
SUMMARY:Late
END:VEVENT
END:VCALENDAR
"""


def test_the_ical_window_is_amsterdam_midnight_and_an_event_without_uid_is_fine():
    from ical_client import events_from_ics
    # 23:00 UTC on the 7th is 00:00 on the 8th in Amsterdam: inside the 8th, not the 7th.
    assert events_from_ics(ICS, date(2026, 12, 7), date(2026, 12, 8)) == []
    events = events_from_ics(ICS, date(2026, 12, 8), date(2026, 12, 9))
    assert [e.title for e in events] == ["Late"] and events[0].uid == ""


def test_when_every_feed_fails_the_first_failure_is_raised():
    from ical_client import read_calendars

    def fetch(url):
        raise RuntimeError(url)

    with pytest.raises(RuntimeError, match="first"):
        read_calendars(["first", "second"], date(2026, 12, 7), date(2026, 12, 8), fetch=fetch)
