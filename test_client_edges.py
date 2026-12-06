"""D2-130: what mutation testing showed the client tests never looked at.

Memory (Supabase), Fitbit, Telegram, ntfy, Twilio and Gmail: what each one
really sends, and the edges of what each one accepts.
"""

import json
from datetime import date, datetime, timedelta, timezone
from email.message import EmailMessage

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


def recorder(answer=b"[]"):
    seen = []

    def opener(req, timeout):
        seen.append({"method": req.get_method(), "url": req.full_url, "data": req.data,
                     "headers": {k.lower(): v for k, v in req.header_items()}})
        return Answer(answer)
    return seen, opener



# --- memory (Supabase) -------------------------------------------------------------------

def test_memory_sends_json_with_its_headers_and_reads_an_empty_answer_as_nothing():
    from memory_store import send
    seen, opener = recorder(b"")
    assert send("POST", "https://m/x", {"apikey": "k"}, {"day": date(2026, 12, 6)}, opener=opener) is None
    assert seen[0]["method"] == "POST" and seen[0]["data"] == b'{"day": "2026-12-06"}'
    assert seen[0]["headers"]["apikey"] == "k"
    seen, opener = recorder(b'[{"a": 1}]')
    assert send("GET", "https://m/x", {}, opener=opener) == [{"a": 1}] and seen[0]["data"] is None


def test_memory_asks_only_the_columns_and_rows_it_needs():
    from memory_store import Memory
    calls = []

    def http(method, url, headers, body=None):
        calls.append((method, url, body))
        return [{"id": 1, "role": "user", "content": "x", "value": {"t": 1}}]

    memory = Memory("https://m", "sb_secret", http=http)
    memory.recent_messages("web", limit=3)
    memory.reactions(datetime(2026, 12, 1, tzinfo=timezone.utc))
    assert memory.get("fitbit") == {"t": 1}
    memory.put("fitbit", {"t": 2})
    memory.log_event("nudge")
    urls = [url for _, url, _ in calls]
    assert "select=role%2Ccontent&channel=eq.web&order=at.desc&limit=3" in urls[0]
    assert "select=at%2Ckind%2Cref%2Creaction%2Creacted_at&at=gte.2026-12-01T00%3A00%3A00%2B00%3A00&order=at.asc" in urls[1]
    assert urls[2].endswith("/kv?select=value&key=eq.fitbit")
    assert calls[3] == ("POST", "https://m/rest/v1/kv?on_conflict=key", [{"key": "fitbit", "value": {"t": 2}}])
    assert calls[4][2][0]["detail"] == {}


# --- Fitbit --------------------------------------------------------------------------------

def test_fitbit_posts_the_form_and_needs_both_tokens():
    from fitbit_client import refresh
    seen, opener = recorder(b'{"access_token": "a", "refresh_token": "r"}')
    assert refresh("id", "secret", "old", opener=opener)["access_token"] == "a"
    assert seen[0]["method"] == "POST" and b"refresh_token=old" in seen[0]["data"]
    for half in (b'{"access_token": "a"}', b'{"refresh_token": "r"}'):
        with pytest.raises(RuntimeError, match="without tokens"):
            refresh("id", "secret", "old", opener=recorder(half)[1])


# --- Telegram ------------------------------------------------------------------------------

def test_telegram_posts_json_and_a_refusal_carries_its_reason():
    from telegram_client import call
    seen, opener = recorder(b'{"ok": true, "result": 1}')
    assert call("T", "sendMessage", {"a": 1}, opener=opener) == 1
    assert seen[0]["method"] == "POST" and seen[0]["headers"]["content-type"] == "application/json"
    with pytest.raises(RuntimeError, match="refused sendMessage: chat not found"):
        call("T", "sendMessage", {}, opener=recorder(b'{"ok": false, "description": "chat not found"}')[1])


# --- ntfy ----------------------------------------------------------------------------------

@pytest.mark.parametrize("priority", [1, 2, 3, 4, 5])
def test_every_ntfy_priority_from_one_to_five_is_sent(priority):
    from notify import send_ntfy
    seen, opener = recorder(b"{}")
    send_ntfy("topic", "t", "x", opener=opener, priority=priority)
    assert seen[0]["headers"]["priority"] == str(priority) and seen[0]["method"] == "POST"


@pytest.mark.parametrize("priority", [0, 6])
def test_an_ntfy_priority_outside_one_to_five_is_refused(priority):
    from notify import send_ntfy
    with pytest.raises(ValueError, match="1 to 5"):
        send_ntfy("topic", "t", "x", opener=recorder()[1], priority=priority)


# --- Twilio --------------------------------------------------------------------------------

def test_an_http_address_is_also_tried_with_port_80():
    from twilio_client import _with_and_without_port
    assert _with_and_without_port("http://dani.example/voice")[2] == "http://dani.example:80/voice"


# --- Gmail ---------------------------------------------------------------------------------

def raw(subject, when):
    message = EmailMessage()
    message["From"], message["To"] = "A <a@b.it>", "i1@student.fontys.nl"
    message["Subject"] = subject
    if when is not None:
        message["Date"] = when
    message.set_content("ciao")
    return message.as_bytes()


class IMAP:
    def __init__(self, messages, broken_fetch=False):
        self.messages, self.broken_fetch, self.searched = messages, broken_fetch, []

    def login(self, user, password):
        pass

    def select(self, box, readonly=False):
        return "OK", [b"1"]

    def search(self, charset, criteria):
        self.searched.append(criteria)
        return "OK", [b" ".join(str(n + 1).encode() for n in range(len(self.messages)))]

    def fetch(self, message_id, parts):
        if self.broken_fetch:
            return "OK", []
        return "OK", [(b"x", self.messages[int(message_id) - 1])]

    def logout(self):
        pass


def test_gmail_searches_from_the_day_before_and_keeps_a_mail_sent_exactly_at_since():
    from mail_client import read_recent
    since = datetime(2026, 12, 5, 8, 0, tzinfo=timezone.utc)
    box = IMAP([raw("Esatta", "Sat, 05 Dec 2026 08:00:00 +0000"), raw("Prima", "Sat, 05 Dec 2026 07:59:00 +0000")])
    found = read_recent("me", "pw", since, school_markers=["fontys.nl"], imap=lambda host, timeout=None: box)
    assert box.searched == ['(SINCE "04-Dec-2026")']
    assert [(m["subject"], m["box"]) for m in found] == [("Esatta", "scuola")]


def test_gmail_skips_an_empty_fetch_and_a_mail_without_a_date_is_kept_and_read_last():
    from mail_client import by_priority, read_recent
    since = datetime(2026, 12, 5, tzinfo=timezone.utc)
    empty = IMAP([raw("x", None)], broken_fetch=True)
    assert read_recent("me", "pw", since, imap=lambda host, timeout=None: empty) == []
    undated = read_recent("me", "pw", since, imap=lambda host, timeout=None: IMAP([raw("Senza data", None)]))
    assert [m["date"] for m in undated] == [None]
    dated = {"subject": "Ciao", "date": (since + timedelta(hours=1)).isoformat(), "box": "gmail", "newsletter": False}
    assert by_priority([undated[0], dated]) == [dated, undated[0]]


def test_a_header_that_cannot_be_decoded_is_kept_as_it_was_written():
    from mail_client import _text
    assert _text("=?x-nessuno?q?Ciao?=") == "=?x-nessuno?q?Ciao?="  # unknown charset
    assert _text("=?utf-8?b?/w==?=") == "=?utf-8?b?/w==?="  # not valid utf-8
