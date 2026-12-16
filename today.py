"""D2-152: her day as a short list, for the MCP server and the iPhone widget.

Two plain functions, tested without the network, that ``mcp_server.py``
exposes as tools:

  - ``get_today(day, time_zone, ...)``  the tasks due that day (Notion), the
    events and the restaurant shifts (her calendars), in time order;
  - ``complete_task(item_id, done, ...)``  ticks or unticks one task in Notion.

Rules (her request of 16 Dec):
  - a source that does not answer is an error that names it, never an empty
    list: an empty day would look like a free day;
  - ids are stable: the same task or the same occurrence of a repeating event
    always gets the same id;
  - the answer is checked by pydantic and stays far below 256 KB;
  - the sources are read in parallel and given at most ``SOURCE_SECONDS``, so
    the whole call stays under 15 seconds.
"""

import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from concurrent.futures import TimeoutError as FutureTimeout
from datetime import date, datetime, time, timedelta
from typing import Literal, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, model_validator

from models import AMSTERDAM
from planner import is_work_event

SOURCE_SECONDS = 10  # each source; the client gives up at 15
MAX_ITEMS = 200
MAX_TITLE = 200
MAX_BYTES = 256 * 1024
# A Notion page id: 32 hex digits, with or without the four dashes.
PAGE_ID = re.compile(r"^[0-9a-fA-F]{8}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{4}-?[0-9a-fA-F]{12}$")
# Unticking a task puts it back here (her choice was not asked: the plan said so).
UNDONE_STATUS = "Not Started"


class SourceError(RuntimeError):
    """A source (Notion or the calendars) did not answer: the call fails."""


class Item(BaseModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1, max_length=MAX_TITLE)
    type: Literal["task", "event", "shift"]
    start: Optional[str]
    end: Optional[str]
    allDay: bool
    done: bool

    @model_validator(mode="after")
    def _times_match_all_day(self):
        if self.allDay and (self.start is not None or self.end is not None):
            raise ValueError("an all-day item has no start and end")
        if not self.allDay:
            if self.start is None or self.end is None:
                raise ValueError("a timed item needs start and end")
            if datetime.fromisoformat(self.start).tzinfo is None:
                raise ValueError("start must carry a UTC offset")
        return self


class Today(BaseModel):
    date: str
    items: list[Item] = Field(max_length=MAX_ITEMS)


class Completed(BaseModel):
    id: str
    done: bool
    changed: bool  # False when the task was already in that state (nothing written)


def parse_day(text):
    """``YYYY-MM-DD`` only; anything else is a clear ValueError."""
    if not isinstance(text, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", text):
        raise ValueError(f"date must be YYYY-MM-DD, got {text!r}")
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise ValueError(f"{text!r} is not a real day") from None


def parse_zone(name):
    """An IANA time zone such as ``Europe/Amsterdam``."""
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, TypeError):
        raise ValueError(f"unknown time zone {name!r}") from None


def _short(title):
    title = " ".join((title or "").split()) or "(senza titolo)"
    return title if len(title) <= MAX_TITLE else title[: MAX_TITLE - 1] + "…"


def task_item(task):
    """A task has a due day, not a time: it is all-day."""
    return {"id": f"task:{task.id}", "title": _short(task.title), "type": "task",
            "start": None, "end": None, "allDay": True, "done": task.status == "Done"}


def event_id(event):
    """``event.key`` is UID + start of this occurrence: the same every read.
    It is hashed so the id is short and shows no private text."""
    digest = hashlib.sha256(event.key.encode()).hexdigest()[:20]
    return f"{'shift' if is_work_event(event) else 'event'}:{digest}"


def event_item(event, zone):
    kind = "shift" if is_work_event(event) else "event"
    if event.all_day:
        start = end = None
    else:
        start = event.start.astimezone(zone).isoformat()
        end = event.end.astimezone(zone).isoformat()
    return {"id": event_id(event), "title": _short(event.title), "type": kind,
            "start": start, "end": end, "allDay": event.all_day, "done": False}


def on_day(event, day, zone):
    """True when the event touches ``day`` in her time zone.

    An all-day event covers its dates (the end date is exclusive, as in
    Google). A timed event counts when it overlaps the day's 24 hours, so a
    shift that ends after midnight is shown on both days."""
    if event.all_day:
        first = event.start.astimezone(AMSTERDAM).date()
        last = event.end.astimezone(AMSTERDAM).date()
        return first <= day < max(last, first + timedelta(days=1))
    day_start = datetime.combine(day, time.min, tzinfo=zone)
    day_end = datetime.combine(day + timedelta(days=1), time.min, tzinfo=zone)
    return event.start < day_end and event.end > day_start


def _order(item):
    """All-day items first (tasks, then events), then by start time."""
    if item["allDay"]:
        return (0, 0 if item["type"] == "task" else 1, 0.0, item["title"].casefold())
    start = datetime.fromisoformat(item["start"]).timestamp()
    return (1, 0, start, item["title"].casefold())


def _read_both(fetch_tasks_due, fetch_events, day, seconds):
    """Read Notion and the calendars in parallel. A source that raises or is
    still busy after ``seconds`` becomes a SourceError naming it."""
    pool = ThreadPoolExecutor(max_workers=2)
    try:
        # Amsterdam days around ``day``: a far time zone can reach into them.
        jobs = {"Notion": pool.submit(fetch_tasks_due, day),
                "calendari": pool.submit(fetch_events, day - timedelta(days=1), day + timedelta(days=2))}
        results = {}
        for name, job in jobs.items():
            try:
                results[name] = job.result(timeout=seconds)
            except FutureTimeout:
                raise SourceError(f"{name} non ha risposto entro {seconds} secondi") from None
            except Exception as failure:
                raise SourceError(f"{name} non ha risposto: {failure}") from None
        return results["Notion"], results["calendari"]
    finally:
        pool.shutdown(wait=False, cancel_futures=True)


def get_today(day_text, time_zone, fetch_tasks_due, fetch_events, seconds=SOURCE_SECONDS):
    """Her day as {"date", "items"}; see the module docstring for the rules.

    ``fetch_tasks_due(day)`` returns the Tasks due that day (any status);
    ``fetch_events(start, end)`` the Events of all her calendars between two
    Amsterdam days."""
    day = parse_day(day_text)
    zone = parse_zone(time_zone)
    tasks, events = _read_both(fetch_tasks_due, fetch_events, day, seconds)
    items = [task_item(task) for task in tasks if task.deadline == day]
    seen = set()
    for event in events:
        if on_day(event, day, zone) and event.key not in seen:
            seen.add(event.key)  # one calendar read twice must not show twice
            items.append(event_item(event, zone))
    items.sort(key=_order)
    answer = Today(date=day.isoformat(), items=items[:MAX_ITEMS]).model_dump()
    if len(json.dumps(answer).encode()) > MAX_BYTES:  # pragma: no cover - 200 short items are ~60 KB
        raise ValueError("the answer is larger than 256 KB")
    return answer


def task_page_id(item_id):
    """``task:<Notion page id>`` → the page id; any other id is refused, so
    events and shifts can never be ticked through ``complete_task``."""
    if not isinstance(item_id, str) or not item_id.startswith("task:"):
        raise ValueError(f"{item_id!r} is not a task id (it must start with 'task:')")
    page_id = item_id[len("task:"):]
    if not PAGE_ID.match(page_id):
        raise ValueError(f"{item_id!r} does not hold a Notion page id")
    return page_id


def complete_task(item_id, done, read_status, write_status):
    """Tick (``done=True``) or untick one task. Idempotent: when the task is
    already in the asked state nothing is written.

    ``read_status(page_id)`` returns the current Status (and refuses a page
    outside her Tasks database); ``write_status(page_id, status)`` writes it
    with read-back. Unticking a Done task puts it back to Not Started; an open
    task asked to be not done stays as it is."""
    if not isinstance(done, bool):
        raise ValueError("done must be true or false")
    page_id = task_page_id(item_id)
    try:
        current = read_status(page_id)
    except ValueError:  # a page outside her Tasks database: refused as it is
        raise
    except Exception as failure:
        raise SourceError(f"Notion non ha risposto: {failure}") from None
    if (current == "Done") == done:
        return {"id": item_id, "done": done, "changed": False}
    try:
        write_status(page_id, "Done" if done else UNDONE_STATUS)
    except Exception as failure:
        raise SourceError(f"Notion non ha confermato la modifica: {failure}") from None
    return {"id": item_id, "done": done, "changed": True}
