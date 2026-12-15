"""D2-136: the reading tracker, with fake measures and a fake Notion."""

from datetime import date

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

import books
from books import Book, LocalMeasures, Reading, average_pages, book_from_page, estimate_end, move_page
from server import create_app
from test_server import Rig

TODAY = date(2026, 11, 10)  # the day of the server rig's clock


class FakeNotion:
    """The books database in a list; ``fail`` makes every call raise like notion_client."""

    def __init__(self, *rows, fail=False):
        self.rows, self.fail, self.writes = list(rows), fail, []

    def load(self):
        if self.fail:
            raise RuntimeError("Notion answered HTTP 503: unavailable")
        return list(self.rows)

    def progress(self, page_id, page, finished_on):
        if self.fail:
            raise RuntimeError("Notion answered HTTP 503: unavailable")
        self.writes.append((page_id, page, finished_on))
        self.rows = [row.model_copy(update={"current_page": page}) if row.id == page_id else row for row in self.rows]

    def create(self, title, total, start):
        book = Book(id="new", title=title, total_pages=total, start=start, status="In lettura")
        self.rows.append(book)
        return book


class BrokenMeasures(LocalMeasures):
    def put_measure(self, day, name, value, source):
        raise RuntimeError("memory could not be reached: timeout")


def reading_book(current=133, total=289, start=date(2026, 11, 1), book_id="b1"):
    return Book(id=book_id, title="Il nome della rosa", total_pages=total, current_page=current,
                start=start, status="In lettura")


def tracker(notion, store=None):
    return Reading(store or LocalMeasures(), notion.load, notion.progress, notion.create)


# --- pure functions --------------------------------------------------------------------


def test_the_pages_of_today_are_added_to_the_current_page():
    assert move_page(133, 289, 0, 25) == 158


def test_the_book_never_goes_past_its_last_page():
    assert move_page(280, 289, 0, 25) == 289


def test_a_second_save_the_same_day_moves_only_the_difference():
    assert move_page(158, 289, 25, 30) == 163  # 25 already counted: +5, not +30


def test_a_correction_down_never_goes_below_page_zero():
    assert move_page(3, 289, 25, 0) == 0


def test_negative_pages_and_an_empty_book_are_refused():
    with pytest.raises(ValueError):
        move_page(10, 289, 0, -5)
    with pytest.raises(ValueError):
        move_page(0, 0, 0, 5)


def test_the_end_date_comes_from_the_average_pages_a_day():
    assert average_pages([20, 30, 25]) == 25
    assert estimate_end(TODAY, 131, 25) == date(2026, 11, 16)  # 131 / 25 → 6 days
    assert estimate_end(TODAY, 0, 25) == TODAY
    assert estimate_end(TODAY, 100, None) is None and average_pages([]) is None


# --- Notion rows --------------------------------------------------------------------------


def page(**props):
    return {"id": "p1", "properties": {
        "Titolo": {"title": [{"plain_text": props.get("title", "Dune")}]},
        "Pagine totali": {"number": props.get("total", 600)},
        "Pagina attuale": {"number": props.get("current")},
        "Inizio": {"date": {"start": "2026-11-01"}},
        "Fine": {"date": None},
        "Stato": {"select": {"name": props["status"]} if "status" in props else None},
        "Autore": {"rich_text": [{"plain_text": a} for a in props.get("author", [])]},
        "Riassunto": {"rich_text": [{"plain_text": props["summary"]}] if "summary" in props else []},
    }}


def test_author_and_summary_are_read_and_empty_when_missing():
    book = book_from_page(page(author=["Frank ", "Herbert"], summary="Spice and sand."))
    assert (book.author, book.summary) == ("Frank Herbert", "Spice and sand.")
    assert (book_from_page(page()).author, book_from_page(page()).summary) == ("", "")


def test_a_notion_row_becomes_a_book_with_empty_fields_filled_safely():
    book = book_from_page(page())
    assert (book.title, book.total_pages, book.current_page, book.status, book.start) == (
        "Dune", 600, 0, "Da leggere", date(2026, 11, 1))


def test_a_row_without_total_pages_or_past_its_end_is_refused():
    with pytest.raises(ValueError, match="not a valid book"):
        book_from_page(page(total=None))
    with pytest.raises(ValueError, match="not a valid book"):
        book_from_page(page(current=700))


def test_query_books_skips_a_half_filled_row_and_save_progress_writes_finito():
    calls = []

    def http(url, headers, body):
        calls.append((url, body))
        return {"results": [page(status="In lettura"), page(title="")], "has_more": False}

    assert [b.title for b in books.query_books("tok", "db", http)] == ["Dune"]
    books.save_progress("tok", "p1", 600, TODAY, http=lambda url, headers, body: calls.append((url, body)))
    assert calls[-1][1]["properties"] == {"Pagina attuale": {"number": 600}, "Stato": {"select": {"name": "Finito"}},
                                          "Fine": {"date": {"start": "2026-11-10"}}}


# --- the steps of the endpoints -------------------------------------------------------------


def test_her_pages_are_saved_in_supabase_and_move_the_book():
    store, notion = LocalMeasures(), FakeNotion(reading_book())
    answer = tracker(notion, store).set_pages(TODAY, 25)
    assert store.rows == {(TODAY, "pages", "app"): 25.0}
    assert notion.writes == [("b1", 158, None)]
    assert (answer["book"]["current_page"], answer["book"]["pages_left"]) == (158, 131)


def test_saving_twice_the_same_day_counts_the_book_once():
    store, notion = LocalMeasures(), FakeNotion(reading_book())
    reading = tracker(notion, store)
    reading.set_pages(TODAY, 25)
    answer = reading.set_pages(TODAY, 30)
    assert notion.writes[-1] == ("b1", 163, None)  # 133 + 30, not 133 + 25 + 30
    assert store.rows == {(TODAY, "pages", "app"): 30.0}
    assert answer["book"]["current_page"] == 163


def test_reaching_the_last_page_sets_finito_and_the_end_date():
    notion = FakeNotion(reading_book(current=280))
    answer = tracker(notion).set_pages(TODAY, 25)
    assert notion.writes == [("b1", 289, TODAY)]
    assert answer["finished"] is True
    assert (answer["book"]["status"], answer["book"]["end"], answer["book"]["pages_left"]) == (
        "Finito", "2026-11-10", 0)


def test_the_end_date_uses_her_pages_since_the_book_started():
    store = LocalMeasures()
    store.put_measure(date(2026, 10, 30), "pages", 100, "app")  # before Inizio: not counted
    store.put_measure(date(2026, 11, 8), "pages", 15, "app")
    store.put_measure(date(2026, 11, 9), "pages", 50, "fitbit")  # not hers from the app: not counted
    answer = tracker(FakeNotion(reading_book()), store).set_pages(TODAY, 25)
    # (15 + 25) / 2 = 20 a day; 131 left → 7 days
    assert answer["book"]["pages_per_day"] == 20
    assert answer["book"]["expected_end"] == "2026-11-17"


def test_with_no_history_the_estimate_uses_todays_pages():
    answer = tracker(FakeNotion(reading_book())).set_pages(TODAY, 25)
    assert answer["book"]["expected_end"] == "2026-11-16"  # 131 / 25 → 6 days


def test_no_current_book_keeps_the_pages_and_says_so():
    store = LocalMeasures()
    notion = FakeNotion(reading_book().model_copy(update={"status": "Finito"}))
    answer = tracker(notion, store).set_pages(TODAY, 25)
    assert answer["book"] is None and "Nessun libro in lettura" in answer["message"]
    assert store.rows == {(TODAY, "pages", "app"): 25.0} and notion.writes == []


def test_the_current_book_is_the_most_recent_in_lettura():
    old = reading_book(start=date(2026, 9, 1), book_id="old")
    new = reading_book(start=date(2026, 11, 5), book_id="new")
    queued = reading_book(start=date(2026, 11, 9), book_id="queued").model_copy(update={"status": "Da leggere"})
    notion = FakeNotion(old, new, queued)
    tracker(notion).set_pages(TODAY, 10)
    assert notion.writes[0][0] == "new"


def test_a_notion_failure_keeps_todays_pages_in_supabase():
    store = LocalMeasures()
    answer = tracker(FakeNotion(reading_book(), fail=True), store).set_pages(TODAY, 25)
    assert store.rows == {(TODAY, "pages", "app"): 25.0}
    assert answer["saved"] is True and "503" in answer["notion_error"]


def test_a_supabase_failure_writes_nothing_in_notion():
    notion = FakeNotion(reading_book())
    with pytest.raises(RuntimeError):
        tracker(notion, BrokenMeasures()).set_pages(TODAY, 25)
    assert notion.writes == []


def test_negative_pages_and_a_book_without_pages_are_refused():
    reading = tracker(FakeNotion())
    with pytest.raises(ValidationError):
        reading.set_pages(TODAY, -1)
    with pytest.raises(ValidationError):
        reading.start(TODAY, "Dune", 0)


def test_a_new_book_starts_in_lettura_with_the_end_from_her_overall_pace():
    store = LocalMeasures()
    store.put_measure(date(2026, 10, 1), "pages", 10, "app")
    store.put_measure(date(2026, 11, 9), "pages", 30, "app")
    notion = FakeNotion()
    answer = tracker(notion, store).start(TODAY, "Dune", 600)
    assert (answer["book"]["status"], answer["book"]["current_page"], answer["book"]["start"]) == (
        "In lettura", 0, "2026-11-10")
    assert answer["book"]["expected_end"] == "2026-12-10"  # 600 / 20 → 30 days
    assert notion.rows[0].title == "Dune"


# --- the endpoints ---------------------------------------------------------------------------


@pytest.fixture
def api(tmp_path):
    rig = Rig(tmp_path)
    notion = FakeNotion(reading_book())
    store = LocalMeasures()
    app = create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None,
                     reading=Reading(store, notion.load, notion.progress, notion.create))
    return TestClient(app), notion, store


def test_the_endpoints_save_pages_show_the_book_and_start_a_new_one(api):
    http, notion, store = api
    assert http.put("/api/books/pages", json={"pages": 25}).json()["book"]["current_page"] == 158
    state = http.get("/api/books").json()
    assert state["enabled"] is True and state["pages_today"] == 25
    assert state["book"]["pages_left"] == 131 and len(state["archive"]) == 1
    created = http.post("/api/books", json={"title": "Dune", "total_pages": 600})
    assert created.status_code == 200 and created.json()["book"]["status"] == "In lettura"


def test_the_endpoints_refuse_invalid_input_and_write_nothing(api):
    http, notion, store = api
    assert http.put("/api/books/pages", json={"pages": -3}).status_code == 422
    assert http.post("/api/books", json={"title": "Dune", "total_pages": 0}).status_code == 422
    assert http.post("/api/books", json={"title": "", "total_pages": 10}).status_code == 422
    assert store.rows == {} and notion.writes == [] and len(notion.rows) == 1


def test_a_supabase_failure_is_a_502_on_the_endpoint(tmp_path):
    rig = Rig(tmp_path)
    notion = FakeNotion(reading_book())
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None,
                                 reading=Reading(BrokenMeasures(), notion.load, notion.progress)))
    answer = http.put("/api/books/pages", json={"pages": 25})
    assert answer.status_code == 502 and "non salvate" in answer.json()["detail"]
    assert notion.writes == []


def test_without_the_tracker_the_books_card_is_off(tmp_path):
    rig = Rig(tmp_path)
    http = TestClient(create_app(rig.live, rig.done.append, None, None, None, rig.path, web_dir=None))
    assert http.get("/api/books").json() == {"enabled": False}
    assert http.put("/api/books/pages", json={"pages": 5}).status_code == 503
