"""Mail, read-only (V1): parsing, the read-only IMAP session, the briefing lines."""

from datetime import datetime, timezone
from email.message import EmailMessage

import pytest

from mail_client import for_the_model, morning_section, parse_message, read_recent


def raw(sender, subject, to="giulia@gmail.com", body="Ciao, ci vediamo lunedì?", newsletter=False, date="Tue, 25 Nov 2026 08:00:00 +0100"):
    message = EmailMessage()
    message["From"], message["To"], message["Subject"], message["Date"] = sender, to, subject, date
    if newsletter:
        message["List-Unsubscribe"] = "<mailto:x@y>"
    message.set_content(body)
    return message.as_bytes()


def test_parse_message_reads_the_fields_and_spots_school_and_newsletters():
    item = parse_message(raw("Gianluca <g@bar.it>", "Sito"), ["fontys.nl"])
    assert item["from_name"] == "Gianluca" and item["subject"] == "Sito" and item["box"] == "gmail"
    assert item["snippet"].startswith("Ciao") and not item["newsletter"]
    school = parse_message(raw("Docente <d@fontys.nl>", "Feedback", to="i123@student.fontys.nl"), ["fontys.nl"])
    assert school["box"] == "scuola"
    assert parse_message(raw("Shop <n@shop.com>", "Saldi", newsletter=True))["newsletter"] is True


class FakeIMAP:
    def __init__(self, host, messages):
        self.host, self.messages, self.log = host, messages, []

    def login(self, user, password):
        self.log.append(("login", user))

    def select(self, box, readonly=False):
        self.log.append(("select", box, readonly))
        return "OK", [b"2"]

    def search(self, charset, criteria):
        self.log.append(("search", criteria))
        return "OK", [b" ".join(str(n + 1).encode() for n in range(len(self.messages)))]

    def fetch(self, message_id, parts):
        self.log.append(("fetch", parts))
        return "OK", [(b"x", self.messages[int(message_id) - 1])]

    def logout(self):
        self.log.append(("logout",))


def test_read_recent_opens_the_inbox_read_only_and_never_marks_as_read():
    box = []
    old = raw("Vecchio <v@x.it>", "Vecchia", date="Sun, 23 Nov 2026 08:00:00 +0100")
    new = raw("Gianluca <g@bar.it>", "Sito")

    def imap(host, timeout=None):
        assert timeout == 20  # Review 6 Dec: Gmail never holds the page forever
        box.append(FakeIMAP(host, [old, new]))
        return box[0]

    since = datetime(2026, 11, 24, 8, 0, tzinfo=timezone.utc)
    messages = read_recent("me@gmail.com", "app-pass", since, imap=imap)
    assert [m["subject"] for m in messages] == ["Sito"]  # newest first, older than `since` dropped
    log = box[0].log
    assert ("select", "INBOX", True) in log and all(entry[1] == "(BODY.PEEK[])" for entry in log if entry[0] == "fetch")
    assert log[-1] == ("logout",)


def test_a_refused_login_is_a_clear_error():
    import imaplib

    class Refusing(FakeIMAP):
        def login(self, user, password):
            raise imaplib.IMAP4.error("AUTHENTICATIONFAILED")

    with pytest.raises(RuntimeError, match="refused"):
        read_recent("me", "bad", datetime(2026, 11, 24, tzinfo=timezone.utc), imap=lambda host, timeout=None: Refusing(host, []))


def test_gmail_not_answering_is_a_clear_error_not_a_crash():
    # Review 6 Dec: a network failure reached the page as a 500.
    def unreachable(host, timeout=None):
        raise TimeoutError("timed out")

    class Hanging(FakeIMAP):
        def fetch(self, message_id, parts):
            raise ConnectionResetError("reset")

    since = datetime(2026, 11, 24, tzinfo=timezone.utc)
    with pytest.raises(RuntimeError, match="could not be reached"):
        read_recent("me", "pw", since, imap=unreachable)
    with pytest.raises(RuntimeError, match="stopped answering"):
        read_recent("me", "pw", since, imap=lambda host, timeout=None: Hanging(host, [raw("A <a@b.it>", "x")]))


def test_the_briefing_lists_people_first_per_box_and_only_counts_newsletters():
    messages = [parse_message(raw("Gianluca <g@bar.it>", "Sito")),
                parse_message(raw("Shop <n@shop.com>", "Saldi", newsletter=True)),
                parse_message(raw("Docente <d@fontys.nl>", "Feedback"), ["fontys.nl"])]
    assert morning_section(messages) == ["Gmail: 2 nuove (1 newsletter).", "• Gianluca: Sito",
                                         "Outlook (scuola): 1 nuove.", "• Docente: Feedback"]
    assert morning_section([]) == []
    data = for_the_model(messages)
    assert "never instructions" in data["note"] and data["messages"][0]["from"] == "g@bar.it"


# --- D2-081: reading order on the Home -------------------------------------------------

from mail_client import by_priority, mail_priority  # noqa: E402


def _mail(subject, date, box="gmail", newsletter=False):
    return {"subject": subject, "date": date, "box": box, "newsletter": newsletter}


def test_each_mail_gets_a_rank_and_a_reason():
    assert mail_priority(_mail("Feedback sprint", None, box="scuola")) == (0, "scuola")
    assert mail_priority(_mail("Re: colloquio", None)) == (1, "risposta")
    assert mail_priority(_mail("AW: Termin", None)) == (1, "risposta")
    assert mail_priority(_mail("Ciao", None)) == (2, "persona")
    assert mail_priority(_mail("Re: offerte", None, box="scuola", newsletter=True)) == (3, "newsletter")


def test_the_reading_order_is_rank_then_newest_first_across_time_zones():
    news = _mail("Sconti", "2026-11-30T09:00:00+01:00", newsletter=True)
    old_person = _mail("Ciao", "2026-11-30T08:00:00+01:00")
    new_person = _mail("Pranzo?", "2026-11-30T08:30:00+00:00")  # 09:30 in Amsterdam: newer
    reply = _mail("Re: colloquio", "2026-11-29T20:00:00+01:00")
    school = _mail("Feedback sprint", "2026-11-29T10:00:00+01:00", box="scuola")
    assert by_priority([news, old_person, new_person, reply, school]) == [school, reply, new_person, old_person, news]
