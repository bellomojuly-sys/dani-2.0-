"""D2-130: what mutation testing showed the Notion tests never looked at.

Each test fails if one line of notion_client is changed: what is sent (body,
headers, method, timeout), the second page of a reading, a broken row followed
by a good one, and the empty values.
"""

import json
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
