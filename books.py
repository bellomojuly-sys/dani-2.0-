"""The reading tracker (D2-136): today's pages and the book she is reading.

Two places, on purpose (Decision Log D2-133):
  - today's pages are a daily measure in Supabase ``measures`` (name "pages",
    source "app"): saved FIRST, so a Notion failure loses nothing;
  - the books archive is a Notion database (her choice, "così rimane fisso"):
    title, total pages, current page, start, end, status.

The current book is the one with Stato "In lettura" (several: the most recent
Inizio). A second save on the same day replaces the first in ``measures``, so
the book moves only by the difference, never twice.

Three layers, each testable on its own:
  - pure functions: ``move_page``, ``average_pages``, ``estimate_end``;
  - Notion mapping and calls: ``book_from_page``, ``query_books``,
    ``save_progress``, ``create_book`` (an injectable ``http``, like notion_client);
  - ``Reading``: the steps of the two endpoints, with the store and the Notion
    calls injected.
"""

import math
import threading
from datetime import date, timedelta
from typing import Literal, Optional

from pydantic import BaseModel, Field, ValidationError, model_validator

from notion_client import API, _headers, _plain_text, _select_name, patch_json, post_json

MEASURE, SOURCE = "pages", "app"
READING, FINISHED, TO_READ = "In lettura", "Finito", "Da leggere"
MAX_PAGES_A_DAY = 2000
OVERALL_DAYS = 365  # the overall average, for a new book, looks at the last year


class PagesBody(BaseModel):
    """PUT /api/books/pages: the pages she read today."""

    pages: int = Field(ge=0, le=MAX_PAGES_A_DAY)


class NewBookBody(BaseModel):
    """POST /api/books: a new book she starts today."""

    title: str = Field(min_length=1, max_length=200)
    total_pages: int = Field(gt=0, le=20000)


class Book(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    total_pages: int = Field(gt=0)
    current_page: int = Field(default=0, ge=0)
    start: Optional[date] = None
    end: Optional[date] = None
    status: Literal["Da leggere", "In lettura", "Finito"] = TO_READ
    author: str = ""
    summary: str = ""  # a few lines about the book, written in Notion, shown on the card

    @model_validator(mode="after")
    def _not_past_the_last_page(self):
        if self.current_page > self.total_pages:
            raise ValueError(f"page {self.current_page} is past the last page ({self.total_pages})")
        return self


# --- pure functions -------------------------------------------------------------


def move_page(current, total, before_today, today):
    """The new current page: moved by today's pages minus what was already
    counted today (a second save moves only the difference), between 0 and the
    last page."""
    if total <= 0:
        raise ValueError("total pages must be more than 0")
    if before_today < 0 or today < 0:
        raise ValueError("pages cannot be negative")
    return max(0, min(total, current + today - before_today))


def average_pages(values):
    """Pages per day over the days she recorded; None with no day."""
    values = [v for v in values if v is not None]
    if not values:
        return None
    return sum(values) / len(values)


def estimate_end(today, pages_left, per_day):
    """The day she finishes at ``per_day`` pages a day, reading from tomorrow;
    today when nothing is left; None when there is no pace to go by."""
    if pages_left <= 0:
        return today
    if not per_day or per_day <= 0:
        return None
    return today + timedelta(days=math.ceil(pages_left / per_day))


def current_book(books):
    """The book "In lettura" with the most recent Inizio, or None."""
    reading = [book for book in books if book.status == READING]
    return max(reading, key=lambda book: book.start or date.min, default=None)


# --- Notion -------------------------------------------------------------------------


def book_from_page(page):
    """One row of the books database → Book. An empty current page is 0 and
    an empty status "Da leggere"; a row without title or total pages raises
    ValueError naming the page."""
    props = page.get("properties", {})

    def day(name):
        start = ((props.get(name) or {}).get("date") or {}).get("start")
        return date.fromisoformat(start[:10]) if start else None

    try:
        return Book(
            id=page["id"],
            title=_plain_text((props.get("Titolo") or {}).get("title")),
            total_pages=(props.get("Pagine totali") or {}).get("number"),
            current_page=(props.get("Pagina attuale") or {}).get("number") or 0,
            start=day("Inizio"),
            end=day("Fine"),
            status=_select_name(props.get("Stato") or {}) or TO_READ,
            author=_plain_text((props.get("Autore") or {}).get("rich_text")),
            summary=_plain_text((props.get("Riassunto") or {}).get("rich_text")),
        )
    except (KeyError, ValueError, ValidationError) as problem:
        raise ValueError(f"Notion page {page.get('id')!r} is not a valid book: {problem}") from None


def query_books(token, database_id, http=post_json):
    """Every book of the archive, most recent start first. A row she left
    half-filled by hand is skipped, never guessed."""
    books, cursor = [], None
    while True:
        body = {"page_size": 100, "sorts": [{"property": "Inizio", "direction": "descending"}]}
        if cursor:
            body["start_cursor"] = cursor
        answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
        for page in answer.get("results", []):
            try:
                books.append(book_from_page(page))
            except ValueError:
                continue
        if not answer.get("has_more"):
            return books
        cursor = answer["next_cursor"]


def save_progress(token, page_id, current_page, finished_on=None, http=patch_json):
    """Write the current page; on the last page also Stato "Finito" and Fine."""
    properties = {"Pagina attuale": {"number": current_page}}
    if finished_on is not None:
        properties["Stato"] = {"select": {"name": FINISHED}}
        properties["Fine"] = {"date": {"start": finished_on.isoformat()}}
    http(f"{API}/pages/{page_id}", _headers(token), {"properties": properties})


def create_book(token, database_id, title, total_pages, start, http=post_json):
    """One new row "In lettura", at page 0, started ``start``; returns the Book."""
    properties = {
        "Titolo": {"title": [{"text": {"content": title}}]},
        "Pagine totali": {"number": total_pages},
        "Pagina attuale": {"number": 0},
        "Inizio": {"date": {"start": start.isoformat()}},
        "Stato": {"select": {"name": READING}},
    }
    page = http(f"{API}/pages", _headers(token), {"parent": {"database_id": database_id}, "properties": properties})
    return Book(id=page["id"], title=title, total_pages=total_pages, current_page=0, start=start, status=READING)


# --- the steps of the endpoints ---------------------------------------------------------


class LocalMeasures:
    """The measures kept in this process when Supabase is not set up (a restart forgets)."""

    def __init__(self):
        self.rows = {}

    def put_measure(self, day, name, value, source):
        self.rows[(day, name, source)] = float(value)

    def measures(self, since):
        return [{"day": day.isoformat(), "name": name, "value": value, "source": source}
                for (day, name, source), value in sorted(self.rows.items()) if day >= since]


class Reading:
    """``measures`` has put_measure / measures (memory_store.Memory or
    LocalMeasures); ``load() -> [Book]``, ``progress(page_id, page, finished_on)``
    and ``create(title, total, start) -> Book`` are the Notion calls, or None
    while the books database is not set up."""

    def __init__(self, measures, load=None, progress=None, create=None):
        self.store = measures if measures is not None else LocalMeasures()
        self._load, self._progress, self._create = load, progress, create
        self.lock = threading.Lock()

    def _pages(self, since):
        """{day: pages} of her own entries since a day."""
        return {date.fromisoformat(row["day"][:10]): int(row["value"])
                for row in self.store.measures(since)
                if row["name"] == MEASURE and row["source"] == SOURCE}

    def _books(self):
        if self._load is None:
            raise RuntimeError("l'archivio dei libri non è collegato (NOTION_BOOKS_DB_ID)")
        return self._load()

    def _describe(self, book, today, pages):
        """The card: the book, pages left and the end date from her pace since Inizio."""
        if book is None:
            return None
        since = book.start or today
        per_day = average_pages([v for d, v in pages.items() if since <= d <= today])
        left = book.total_pages - book.current_page
        end = estimate_end(today, left, per_day)
        return {**book.model_dump(mode="json"), "pages_left": left,
                "pages_per_day": round(per_day, 1) if per_day else None,
                "expected_end": end.isoformat() if end else None}

    def status(self, today):
        """GET: today's pages, the current book and the archive. Notion failing
        still shows today's pages, with the error."""
        pages = self._pages(today - timedelta(days=OVERALL_DAYS))
        answer = {"today": today.isoformat(), "pages_today": pages.get(today), "book": None,
                  "archive": [], "notion_error": None}
        try:
            books = self._books()
        except RuntimeError as failure:
            answer["notion_error"] = str(failure)
            return answer
        book = current_book(books)
        answer["book"] = self._describe(book, today, pages)
        if book is None:
            answer["message"] = "Nessun libro in lettura: inizia un nuovo libro."
        answer["archive"] = [entry.model_dump(mode="json") for entry in books]
        return answer

    def set_pages(self, today, pages):
        """PUT: save today's pages in Supabase first, then move the current book
        by the difference with what was already saved today. A Supabase failure
        raises (nothing written anywhere); a Notion failure is reported in
        ``notion_error`` with the pages kept."""
        pages = PagesBody(pages=pages).pages  # a negative number raises, never guessed
        with self.lock:
            history = self._pages(today - timedelta(days=OVERALL_DAYS))
            before = history.get(today, 0)
            self.store.put_measure(today, MEASURE, pages, SOURCE)
            history[today] = pages
            answer = {"today": today.isoformat(), "pages_today": pages, "saved": True,
                      "book": None, "finished": False, "notion_error": None}
            try:
                book = current_book(self._books())
                if book is None:
                    answer["message"] = "Pagine salvate. Nessun libro in lettura: inizia un nuovo libro."
                    return answer
                page = move_page(book.current_page, book.total_pages, before, pages)
                finished_on = today if page == book.total_pages else None
                if page != book.current_page or finished_on:
                    self._progress(book.id, page, finished_on)
                book = book.model_copy(update={"current_page": page})
                if finished_on:
                    book = book.model_copy(update={"status": FINISHED, "end": finished_on})
                    answer["finished"] = True
            except RuntimeError as failure:
                answer["notion_error"] = f"Pagine salvate, ma il libro non è stato aggiornato: {failure}"
                return answer
        answer["book"] = self._describe(book, today, history)
        return answer

    def start(self, today, title, total_pages):
        """POST: a new book "In lettura" from today, with the end date from her
        overall pace (all her days of the last year)."""
        body = NewBookBody(title=title, total_pages=total_pages)  # total <= 0 raises
        if self._create is None:
            raise RuntimeError("l'archivio dei libri non è collegato (NOTION_BOOKS_DB_ID)")
        book = self._create(body.title.strip(), body.total_pages, today)
        per_day = average_pages(list(self._pages(today - timedelta(days=OVERALL_DAYS)).values()))
        end = estimate_end(today, book.total_pages, per_day)
        return {"book": {**book.model_dump(mode="json"), "pages_left": book.total_pages,
                         "pages_per_day": round(per_day, 1) if per_day else None,
                         "expected_end": end.isoformat() if end else None}}
