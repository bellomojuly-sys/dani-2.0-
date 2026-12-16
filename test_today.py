"""D2-151: the two tools of the MCP server as plain functions, offline.

Fake sources stand in for Notion and the calendars; no test touches the network.
"""

import json
import time as clock
from datetime import date, datetime

import pytest

import notion_client
import today
from models import AMSTERDAM, Event, Task

DAY = date(2026, 12, 16)
PAGE = "11111111-1111-1111-1111-111111111111"


def at(hour, minute=0, day=DAY):
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=AMSTERDAM)


def task(title, status="Not Started", page=PAGE, deadline=DAY):
    return Task(id=page, title=title, status=status, deadline=deadline)


def event(title, start, end, calendar="personale", uid="", all_day=False):
    return Event(calendar=calendar, title=title, start=start, end=end, uid=uid or title, all_day=all_day)


SHIFT = event("Turno sala", at(17), at(23), calendar="Lavoro (Eitje)", uid="shift-1")
LESSON = event("Lezione", at(9), at(11), calendar="Università", uid="lesson-1")
HOLIDAY = event("Compleanno", at(0), at(0, 0, date(2026, 12, 17)), uid="bday", all_day=True)


def read(tasks=(), events=(), day="2026-12-16", zone="Europe/Amsterdam"):
    return today.get_today(day, zone, lambda d: list(tasks), lambda start, end: list(events))


# --- get_today ------------------------------------------------------------------

def test_items_are_typed_and_in_time_order_all_day_first():
    answer = read([task("Scrivi report", "Done"), task("Chiama Ruud", page="2" * 32)], [SHIFT, LESSON, HOLIDAY])
    assert answer["date"] == "2026-12-16"
    assert [(i["type"], i["title"]) for i in answer["items"]] == [
        ("task", "Chiama Ruud"), ("task", "Scrivi report"),  # all-day: tasks first, by title
        ("event", "Compleanno"),  # then all-day events
        ("event", "Lezione"), ("shift", "Turno sala"),  # then by start time
    ]
    report = answer["items"][1]
    assert report == {"id": f"task:{PAGE}", "title": "Scrivi report", "type": "task",
                      "start": None, "end": None, "allDay": True, "done": True}


def test_timed_items_carry_the_offset_of_the_asked_time_zone():
    item = read(events=[LESSON])["items"][0]
    assert item["start"] == "2026-12-16T09:00:00+01:00" and item["end"] == "2026-12-16T11:00:00+01:00"
    assert item["allDay"] is False and item["done"] is False
    # 09:00 in Amsterdam is 03:00 in New York; the day there still holds it.
    item = read(events=[LESSON], zone="America/New_York")["items"][0]
    assert item["start"] == "2026-12-16T03:00:00-05:00"


def test_all_day_events_have_null_times():
    item = read(events=[HOLIDAY])["items"][0]
    assert item["allDay"] is True and item["start"] is None and item["end"] is None


def test_ids_are_stable_across_reads_and_differ_between_occurrences():
    next_week = event("Turno sala", at(17, day=date(2026, 12, 23)), at(23, day=date(2026, 12, 23)),
                      calendar="Lavoro (Eitje)", uid="shift-1")
    first = read(events=[SHIFT])["items"][0]["id"]
    again = read(events=[SHIFT.model_copy()])["items"][0]["id"]
    other = today.event_id(next_week)
    assert first == again and first.startswith("shift:")
    assert other != first  # same weekly shift, another occurrence


def test_only_the_asked_day_is_kept():
    yesterday = event("Ieri", at(10, day=date(2026, 12, 15)), at(11, day=date(2026, 12, 15)))
    late = event("Notte", at(23), at(1, day=date(2026, 12, 17)))  # crosses midnight: shown
    old_task = task("Vecchio", deadline=date(2026, 12, 15))
    answer = read([old_task], [yesterday, late])
    assert [i["title"] for i in answer["items"]] == ["Notte"]


def test_an_event_read_twice_is_shown_once():
    assert len(read(events=[LESSON, LESSON])["items"]) == 1


def test_a_source_that_fails_is_an_error_not_an_empty_list():
    def broken(*args):
        raise RuntimeError("Notion answered HTTP 502")

    with pytest.raises(today.SourceError, match="Notion non ha risposto: Notion answered HTTP 502"):
        today.get_today("2026-12-16", "Europe/Amsterdam", broken, lambda s, e: [])
    with pytest.raises(today.SourceError, match="calendari non ha risposto"):
        today.get_today("2026-12-16", "Europe/Amsterdam", lambda d: [], broken)


def test_a_slow_source_is_an_error_within_the_time_limit():
    def slow(*args):
        clock.sleep(2)
        return []

    started = clock.monotonic()
    with pytest.raises(today.SourceError, match="calendari non ha risposto entro 0.2 secondi"):
        today.get_today("2026-12-16", "Europe/Amsterdam", lambda d: [], slow, seconds=0.2)
    assert clock.monotonic() - started < 1  # it does not wait for the slow source


@pytest.mark.parametrize("bad", ["16-12-2026", "2026-02-30", "", None])
def test_a_wrong_date_is_refused(bad):
    with pytest.raises(ValueError, match="date must be|not a real day"):
        read(day=bad)


def test_an_unknown_time_zone_is_refused():
    with pytest.raises(ValueError, match="unknown time zone"):
        read(zone="Mars/Olympus")


def test_long_days_stay_small():
    many = [event(f"Evento {n} " + "x" * 400, at(10), at(11), uid=f"u{n}") for n in range(500)]
    answer = read(events=many)
    assert len(answer["items"]) == today.MAX_ITEMS
    assert all(len(i["title"]) <= today.MAX_TITLE for i in answer["items"])
    assert len(json.dumps(answer).encode()) < 256 * 1024


def test_a_broken_item_is_refused_by_the_model():
    with pytest.raises(ValueError, match="all-day item has no start"):
        today.Item(id="x", title="t", type="task", start="2026-12-16T10:00:00+01:00", end=None,
                   allDay=True, done=False)
    with pytest.raises(ValueError, match="needs start and end"):
        today.Item(id="x", title="t", type="event", start=None, end=None, allDay=False, done=False)
    with pytest.raises(ValueError, match="UTC offset"):
        today.Item(id="x", title="t", type="event", start="2026-12-16T10:00:00", end="2026-12-16T11:00:00",
                   allDay=False, done=False)


# --- complete_task --------------------------------------------------------------

class FakeNotion:
    def __init__(self, status):
        self.status = status
        self.writes = []

    def read(self, page_id):
        return self.status

    def write(self, page_id, status):
        self.writes.append((page_id, status))
        self.status = status


def test_ticking_an_open_task_writes_done():
    notion = FakeNotion("In Progress")
    result = today.complete_task(f"task:{PAGE}", True, notion.read, notion.write)
    assert result == {"id": f"task:{PAGE}", "done": True, "changed": True}
    assert notion.writes == [(PAGE, "Done")]


def test_ticking_twice_writes_once():
    notion = FakeNotion("Not Started")
    today.complete_task(f"task:{PAGE}", True, notion.read, notion.write)
    second = today.complete_task(f"task:{PAGE}", True, notion.read, notion.write)
    assert second["changed"] is False and len(notion.writes) == 1


def test_unticking_puts_a_done_task_back_to_not_started():
    notion = FakeNotion("Done")
    assert today.complete_task(f"task:{PAGE}", False, notion.read, notion.write)["changed"] is True
    assert notion.writes == [(PAGE, "Not Started")]


def test_unticking_an_open_task_changes_nothing():
    notion = FakeNotion("Waiting")
    assert today.complete_task(f"task:{PAGE}", False, notion.read, notion.write)["changed"] is False
    assert notion.writes == []


@pytest.mark.parametrize("bad", ["shift:abc", "event:abc", "task:not-a-page", PAGE, 42])
def test_only_task_ids_can_be_ticked(bad):
    notion = FakeNotion("Not Started")
    with pytest.raises(ValueError, match="not a task id|Notion page id"):
        today.complete_task(bad, True, notion.read, notion.write)
    assert notion.writes == []


def test_done_must_be_a_boolean():
    with pytest.raises(ValueError, match="true or false"):
        today.complete_task(f"task:{PAGE}", "yes", FakeNotion("Done").read, None)


def test_notion_down_is_an_error():
    def down(*args):
        raise RuntimeError("Notion could not be reached")

    with pytest.raises(today.SourceError, match="Notion non ha risposto"):
        today.complete_task(f"task:{PAGE}", True, down, None)
    with pytest.raises(today.SourceError, match="non ha confermato"):
        today.complete_task(f"task:{PAGE}", True, FakeNotion("Not Started").read, down)


def test_a_page_outside_the_tasks_database_is_refused_as_it_is():
    def outside(page_id):
        raise ValueError("page is not a task of the Tasks database")

    with pytest.raises(ValueError, match="not a task of the Tasks database"):
        today.complete_task(f"task:{PAGE}", True, outside, None)


# --- the two Notion reads ---------------------------------------------------------

def notion_page(status="Done", database="db-1"):
    return {"id": PAGE, "parent": {"type": "database_id", "database_id": database},
            "properties": {"Task Name": {"title": [{"plain_text": "Scrivi report"}]},
                           "Status": {"select": {"name": status}},
                           "Due Date": {"date": {"start": "2026-12-16"}}}}


def test_query_tasks_due_asks_for_that_day_and_follows_pages():
    bodies = []

    def http(url, headers, body):
        bodies.append(body)
        if "start_cursor" not in body:
            return {"results": [notion_page()], "has_more": True, "next_cursor": "c2"}
        return {"results": [notion_page("Not Started")], "has_more": False}

    tasks = notion_client.query_tasks_due("tok", "db-1", DAY, http=http)
    assert [t.status for t in tasks] == ["Done", "Not Started"]
    assert bodies[0]["filter"] == {"property": "Due Date", "date": {"equals": "2026-12-16"}}
    assert bodies[1]["start_cursor"] == "c2"


def test_task_status_reads_a_page_of_the_tasks_database():
    page = notion_page("In Progress", database="db1db1")
    assert notion_client.task_status("tok", "db1-db1", PAGE, http=lambda url, headers: page) == "In Progress"


def test_task_status_refuses_a_page_of_another_database():
    page = notion_page(database="someone-else")
    with pytest.raises(ValueError, match="not a task of the Tasks database"):
        notion_client.task_status("tok", "db-1", PAGE, http=lambda url, headers: page)
