"""D2-130: what mutation testing showed the Notion tests never looked at.

Each test fails if one line of notion_client is changed: what is sent (body,
headers, method, timeout), the second page of a reading, a broken row followed
by a good one, and the empty values.
"""

import json

import pytest
from datetime import date

from notion_client import (API, database_rows, get_json, page_text, patch_json, post_json, query_done_times,
                           query_focus, query_mood, save_mood, task_from_page, task_steps, _value)


class Answer:
    def __init__(self, body):
        self.body = body

    def read(self):
        return self.body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def test_what_is_sent_is_the_body_the_headers_the_method_and_the_timeout():
    sent = []

    def opener(req, timeout):
        sent.append((req.get_method(), req.data, req.get_header("Authorization"), timeout))
        return Answer(b"{}")

    post_json("https://x", {"Authorization": "Bearer t"}, {"a": 1}, opener=opener, timeout=7)
    patch_json("https://x", {"Authorization": "Bearer t"}, {"b": 2}, opener=opener, timeout=8)
    get_json("https://x", {"Authorization": "Bearer t"}, opener=opener, timeout=9)
    assert sent == [("POST", json.dumps({"a": 1}).encode(), "Bearer t", 7),
                    ("PATCH", json.dumps({"b": 2}).encode(), "Bearer t", 8),
                    ("GET", None, "Bearer t", 9)]


def test_a_task_without_the_next_action_box_is_not_a_next_action():
    page = {"id": "p", "properties": {"Task Name": {"title": [{"plain_text": "Mail"}]},
                                      "Status": {"select": {"name": "Not Started"}}}}
    assert task_from_page(page).next_action is False


def test_done_times_ask_only_rows_with_an_estimate_and_a_real_time():
    asked = []
    query_done_times("t", "db", http=lambda url, headers, body: asked.append(body) or {"results": []})
    filters = asked[0]["filter"]["and"]
    assert {"property": "Estimated Time", "number": {"is_not_empty": True}} in filters
    assert {"property": "Actual Time", "number": {"is_not_empty": True}} in filters


def test_the_second_page_of_blocks_is_asked_with_the_whole_address():
    asked = []

    def http(url, headers):
        asked.append(url)
        return {"results": [], "has_more": len(asked) == 1, "next_cursor": "n2"}

    page_text("tok", "pg", http=http)
    assert asked == [f"{API}/blocks/pg/children?page_size=100",
                     f"{API}/blocks/pg/children?page_size=100&start_cursor=n2"]


def test_a_page_exactly_at_the_limit_is_not_cut():
    paragraph = {"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "a" * 10}]}}
    later = {"type": "paragraph", "paragraph": {"rich_text": [{"plain_text": "b"}]}}
    assert page_text("tok", "pg", http=lambda url, h: {"results": [paragraph], "has_more": False}, limit=10) == "a" * 10
    # Exactly full is not over the limit: the next block is still read, then the page is cut.
    text = page_text("tok", "pg", http=lambda url, h: {"results": [paragraph, later], "has_more": False}, limit=10)
    assert text == "a" * 10 + "\n[... page cut here]"


def test_the_goal_is_the_first_obiettivo_line_and_keeps_its_own_colons():
    def block(kind, text):
        return {"type": kind, kind: {"rich_text": [{"plain_text": text}]}}

    answer = {"results": [block("paragraph", "Obiettivo: pagina pronta: con foto"),
                          block("paragraph", "Obiettivo: un altro")]}
    assert task_steps("t", "p", http=lambda url, h: answer)["goal"] == "pagina pronta: con foto"


def test_a_broken_week_or_day_row_does_not_stop_the_good_rows_after_it():
    def http(rows):
        return lambda url, headers, body: {"results": rows, "has_more": False}

    weeks = query_focus("t", "db", date(2026, 11, 1), http=http([
        {"id": "x", "properties": {"Week": {"date": None}}},
        {"id": "f", "properties": {"Week": {"date": {"start": "2026-11-23"}}, "Focus": {"rich_text": []}}}]))
    assert list(weeks) == [date(2026, 11, 23)]
    days = query_mood("t", "db", date(2026, 11, 1), http=http([
        {"id": "x", "properties": {"Day": {"date": {"start": "2026-11-24"}}, "Energy": {"number": 9}}},
        {"id": "m", "properties": {"Day": {"date": {"start": "2026-11-25"}}, "Energy": {"number": 3},
                                   "Sleep": {"number": 7.5}, "Note": {"rich_text": []}}}]))
    assert list(days) == [date(2026, 11, 25)] and days[date(2026, 11, 25)][0].sleep == 7.5


def test_a_mood_note_is_written_when_there_is_one():
    from mood import Mood
    sent = []
    save_mood("t", "db", date(2026, 11, 25), Mood(energy=4, note="bene"), create=lambda url, h, body: sent.append(body)
              or {"id": "m"})
    assert sent[0]["properties"]["Note"] == {"rich_text": [{"text": {"content": "bene"}}]}


def test_each_kind_of_value_and_an_empty_one():
    assert _value({"type": "multi_select", "multi_select": [{"name": "a"}, {"name": "b"}]}) == "a, b"
    assert _value({"type": "number", "number": None}) == "" and _value({"type": "number", "number": 2.5}) == "2.5"
    assert _value({"type": "checkbox", "checkbox": False}) == "" and _value({"type": "checkbox", "checkbox": True}) == "sì"
    assert _value({"type": "rich_text", "rich_text": [{"plain_text": "x"}]}) == "x"


def test_database_rows_ask_the_right_database_and_a_row_without_details_is_just_its_title():
    asked = []

    def http(url, headers, body):
        asked.append((url, headers["Authorization"]))
        return {"results": [{"properties": {"Name": {"type": "title", "title": [{"plain_text": "Solo"}]}}}]}

    assert database_rows("tok", "db1", http=http) == ["Solo"]
    assert asked == [(f"{API}/databases/db1/query", "Bearer tok")]


# --- every call carries the token, goes to Notion's API and asks at most 100 rows -------------

def _calls():
    from datetime import datetime, timezone

    from mood import Mood
    from notion_client import (create_task, mark_done, park_idea, query_open_tasks, query_projects,
                               query_recent_done, query_usage, save_focus, save_usage, search, set_actual_time,
                               set_status)
    from usage import UsageRow
    day, row = date(2026, 12, 7), UsageRow(day=date(2026, 12, 7), model="m", kind="chat")
    since = datetime(2026, 12, 1, tzinfo=timezone.utc)
    return {
        "create_task": lambda h: create_task("tok", "db", "Mail", http=h),
        "set_status": lambda h: set_status("tok", "p1", "Done", http=h),
        "set_actual_time": lambda h: set_actual_time("tok", "p1", 30, http=h),
        "mark_done": lambda h: mark_done("tok", "p1", http=h),
        "park_idea": lambda h: park_idea("tok", "db", "idea", http=h),
        "query_open_tasks": lambda h: query_open_tasks("tok", "db", http=h),
        "query_recent_done": lambda h: query_recent_done("tok", "db", since, http=h),
        "query_done_times": lambda h: query_done_times("tok", "db", http=h),
        "query_projects": lambda h: query_projects("tok", "db", http=h),
        "query_usage": lambda h: query_usage("tok", "db", day, http=h),
        "query_focus": lambda h: query_focus("tok", "db", day, http=h),
        "query_mood": lambda h: query_mood("tok", "db", day, http=h),
        "save_usage new": lambda h: save_usage("tok", "db", row, create=h, update=None),
        "save_usage again": lambda h: save_usage("tok", "db", row, "p1", create=None, update=h),
        "save_focus new": lambda h: save_focus("tok", "db", day, "x", create=h, update=None),
        "save_focus again": lambda h: save_focus("tok", "db", day, "x", "p1", create=None, update=h),
        "save_mood new": lambda h: save_mood("tok", "db", day, Mood(energy=3), create=h, update=None),
        "save_mood again": lambda h: save_mood("tok", "db", day, Mood(energy=3), "p1", create=None, update=h),
        "search": lambda h: search("tok", "x", http=h),
        "database_rows": lambda h: database_rows("tok", "db", http=h),
        "page_text": lambda h: page_text("tok", "p1", http=lambda url, headers: h(url, headers, None)),
        "task_steps": lambda h: task_steps("tok", "p1", http=lambda url, headers: h(url, headers, None)),
    }


@pytest.mark.parametrize("name", list(_calls()))
def test_every_notion_call_carries_the_token_and_a_whole_request(name):
    seen = []

    def http(url, headers, body):
        seen.append((url, headers, body))
        properties = (body or {}).get("properties") or {}
        return {"id": "p1", "results": [], "has_more": False, "properties": properties, "object": "page"}

    try:
        _calls()[name](http)
    except (RuntimeError, ValueError):
        pass  # a read-back of this fake answer may be refused: what was sent is what counts here
    assert seen, name
    for url, headers, body in seen:
        assert url.startswith(API + "/") and headers["Authorization"] == "Bearer tok", name
        if body is not None:
            assert body.get("page_size", 100) <= 100 and (body.get("properties") or body.get("filter")
                                                          or body.get("sorts") or "query" in body), name


def test_a_new_task_carries_its_area_and_estimate_and_one_minute_is_a_real_time():
    from notion_client import create_task, set_actual_time
    sent = []

    def http(url, headers, body):
        sent.append(body)
        return {"id": "p1", "properties": {**body["properties"], "Status": {"select": {"name": "Not Started"}},
                                           "Actual Time": {"number": 1}}}

    with pytest.raises(ValueError):  # this fake answer has no plain_text title: only what was sent counts
        create_task("tok", "db", "Mail", area="University", duration_minutes=45, http=http)
    assert sent[0]["properties"]["Area"] == {"select": {"name": "University"}}
    assert sent[0]["properties"]["Estimated Time"] == {"number": 45}
    assert set_actual_time("tok", "p1", 1, http=http) is True


def test_empty_usage_counts_are_zero_and_database_rows_asks_the_newest_first():
    from notion_client import usage_from_page
    page = {"id": "u", "properties": {"Day": {"date": {"start": "2026-12-07"}}, "Model": {"rich_text": [{"plain_text": "m"}]},
                                      "Kind": {"rich_text": [{"plain_text": "chat"}]}, "Input tokens": {"number": None},
                                      "Output tokens": {"number": None}, "Calls": {"number": None}}}
    row, _ = usage_from_page(page)
    assert (row.input_tokens, row.output_tokens, row.calls) == (0, 0, 0)
    bodies = []
    database_rows("tok", "db", http=lambda url, h, body: bodies.append(body) or {"results": []}, limit=500)
    assert bodies == [{"page_size": 100, "sorts": [{"timestamp": "last_edited_time", "direction": "descending"}]}]


def test_a_notion_date_with_a_time_is_read_as_its_day():
    # D2-130: Notion sends "2026-12-07T10:00:00.000+01:00" when a date has a time; only the day counts.
    from notion_client import (_value, project_from_page, query_focus, query_mood, task_from_page,
                               usage_from_page)
    from test_notion_client import _project_page
    when = "2026-12-07T10:00:00.000+01:00"
    day = date(2026, 12, 7)
    task = task_from_page({"id": "t", "properties": {"Task Name": {"title": [{"plain_text": "A"}]},
                                                     "Status": {"select": {"name": "Not Started"}},
                                                     "Earliest Start": {"date": {"start": when}}}})
    assert task.earliest_start == day
    assert project_from_page(_project_page(**{"Due Date": {"date": {"start": when}}})).due == day
    usage = {"id": "u", "properties": {"Day": {"date": {"start": when}}, "Model": {"rich_text": [{"plain_text": "m"}]},
                                       "Kind": {"rich_text": [{"plain_text": "chat"}]}, "Input tokens": {"number": 1},
                                       "Output tokens": {"number": 1}, "Calls": {"number": 1}}}
    assert usage_from_page(usage)[0].day == day
    page = {"id": "w", "properties": {"Week": {"date": {"start": when}}, "Day": {"date": {"start": when}},
                                      "Energy": {"number": 3}}}
    answer = lambda url, h, body: {"results": [page]}  # noqa: E731
    assert list(query_focus("t", "db", day, http=answer)) == [day]
    assert list(query_mood("t", "db", day, http=answer)) == [day]
    assert _value({"type": "date", "date": {"start": when}}) == "2026-12-07"
