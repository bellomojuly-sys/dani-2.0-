"""Calendars are read offline from fixtures/calendar.ics (one weekly lesson,
one one-off call, one all-day event). Nothing here downloads anything."""

from datetime import date, datetime

import pytest

from ical_client import events_from_ics, fetch_bytes, read_calendars, split_urls, to_https
from models import AMSTERDAM

with open("fixtures/calendar.ics", "rb") as handle:
    ICS = handle.read()


def test_window_returns_the_three_occurrences_in_order():
    events = events_from_ics(ICS, date(2026, 11, 9), date(2026, 11, 16))
    assert [event.title for event in events] == ["Lezione MA-AAI", "Call con Ruud", "Demo Sprint 3"]


def test_weekly_event_appears_every_week_in_a_two_week_window():
    events = events_from_ics(ICS, date(2026, 11, 9), date(2026, 11, 23))
    lessons = [event for event in events if event.title == "Lezione MA-AAI"]
    assert [event.start.date() for event in lessons] == [date(2026, 11, 10), date(2026, 11, 17)]


def test_times_are_amsterdam_and_survive_the_winter_time_change():
    # 13 Oct is still summer time (+02:00); 10 Nov is winter time (+01:00).
    # The lesson stays at 09:00 local in both weeks.
    october = events_from_ics(ICS, date(2026, 10, 12), date(2026, 10, 19))[0]
    november = events_from_ics(ICS, date(2026, 11, 9), date(2026, 11, 16))[0]
    assert october.start == datetime(2026, 10, 13, 9, 0, tzinfo=AMSTERDAM)
    assert november.start == datetime(2026, 11, 10, 9, 0, tzinfo=AMSTERDAM)
    assert october.start.utcoffset().total_seconds() == 2 * 3600
    assert november.start.utcoffset().total_seconds() == 1 * 3600


def test_all_day_event_is_flagged_and_starts_at_midnight():
    events = events_from_ics(ICS, date(2026, 11, 13), date(2026, 11, 14))
    assert events[0].all_day is True
    assert events[0].start == datetime(2026, 11, 13, 0, 0, tzinfo=AMSTERDAM)


def test_calendar_name_comes_from_the_feed():
    assert events_from_ics(ICS, date(2026, 11, 9), date(2026, 11, 16))[0].calendar == "studio"


def test_escaped_text_is_unescaped_in_calendar_name_and_title():
    # The Fontys Canvas feed names itself "Bellomo\, Giulia G. Calendar (Canvas)";
    # the backslash is iCal escaping (RFC 5545), not part of the name.
    ics = ICS.replace(
        b"X-WR-CALNAME:studio", b"X-WR-CALNAME:Bellomo\\, Giulia G. Calendar (Canvas)"
    ).replace(b"SUMMARY:Lezione MA-AAI", b"SUMMARY:Week 11\\; check-in\\, portfolio")
    event = events_from_ics(ics, date(2026, 11, 9), date(2026, 11, 16))[0]
    assert event.calendar == "Bellomo, Giulia G. Calendar (Canvas)"
    assert event.title == "Week 11; check-in, portfolio"


def test_a_literal_backslash_survives_unescaping():
    ics = ICS.replace(b"SUMMARY:Lezione MA-AAI", b"SUMMARY:path \\\\tmp\\, ok")
    event = events_from_ics(ics, date(2026, 11, 9), date(2026, 11, 16))[0]
    assert event.title == "path \\tmp, ok"


def test_an_empty_window_has_no_events():
    assert events_from_ics(ICS, date(2026, 11, 14), date(2026, 11, 16)) == []


def test_read_calendars_merges_feeds_and_sorts_by_start():
    fetched = []

    def fake_fetch(url):
        fetched.append(url)
        return ICS

    events = read_calendars(["u1", "u2"], date(2026, 11, 9), date(2026, 11, 16), fetch=fake_fetch)
    assert fetched == ["u1", "u2"]
    assert len(events) == 6
    assert [event.start for event in events] == sorted(event.start for event in events)


def test_a_broken_feed_is_skipped_and_the_others_still_arrive():
    def fake_fetch(url):
        if url == "broken":
            raise ValueError("a calendar address answered HTTP 404")
        return ICS

    events = read_calendars(["broken", "u1"], date(2026, 11, 9), date(2026, 11, 16), fetch=fake_fetch)
    assert len(events) == 3


def test_when_every_feed_fails_the_error_is_raised():
    def fake_fetch(url):
        raise ValueError("a calendar address answered HTTP 404")

    with pytest.raises(ValueError, match="404"):
        read_calendars(["a", "b"], date(2026, 11, 9), date(2026, 11, 16), fetch=fake_fetch)


def test_split_urls_ignores_blanks():
    assert split_urls(" a , ,b,") == ["a", "b"]
    assert split_urls(None) == []


def test_malformed_ics_is_refused():
    with pytest.raises(ValueError):
        events_from_ics(b"not a calendar", date(2026, 11, 9), date(2026, 11, 16))


def test_occurrences_of_a_repeating_event_share_the_uid_but_not_the_key():
    from datetime import date as _date

    events = events_from_ics(open("fixtures/calendar.ics", "rb").read(), _date(2026, 11, 10), _date(2026, 11, 24))
    lessons = [event for event in events if event.title == "Lezione MA-AAI"]
    assert len(lessons) >= 2 and lessons[0].uid and lessons[0].uid == lessons[1].uid
    assert lessons[0].key != lessons[1].key


def test_a_webcal_link_is_downloaded_over_https():
    asked = []

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *exc):
            return False

        def read(self):
            return b"ics"

    def opener(url, timeout):
        asked.append(url)
        return Response()

    assert fetch_bytes("webcal://example.com/cal/secret.ics", opener=opener) == b"ics"
    assert asked == ["https://example.com/cal/secret.ics"]


def test_an_https_address_is_left_unchanged():
    assert to_https("https://example.com/a.ics") == "https://example.com/a.ics"
    assert to_https("WEBCAL://example.com/a.ics") == "https://example.com/a.ics"


def test_a_deadline_with_no_length_is_skipped_and_the_feed_still_arrives():
    """Canvas deadlines start and end at the same minute: not time, and never the reason a feed is lost."""
    deadline = (b"BEGIN:VEVENT\r\nUID:due-1\r\nSUMMARY:Assignment due\r\n"
                b"DTSTART:20261111T225900Z\r\nDTEND:20261111T225900Z\r\nEND:VEVENT\r\n")
    feed = ICS.replace(b"END:VCALENDAR", deadline + b"END:VCALENDAR")
    events = events_from_ics(feed, date(2026, 11, 9), date(2026, 11, 16))
    assert [event.title for event in events] == ["Lezione MA-AAI", "Call con Ruud", "Demo Sprint 3"]
