"""The typed objects Dani works with: a Task read from Notion and an Event read
from a Google Calendar iCal feed.

Both are pydantic models, so data from outside is validated before it is used:
a missing or wrong field raises a clear ValidationError instead of being
silently accepted (the same rule as DaniAnswer in answer.py).
"""

from datetime import date, datetime
from typing import Literal, Optional
from zoneinfo import ZoneInfo

from pydantic import BaseModel, Field, model_validator

# Giulia lives in the Netherlands: every time Dani shows is Amsterdam time.
AMSTERDAM = ZoneInfo("Europe/Amsterdam")


class Step(BaseModel):
    """One sub-phase of a task, a to-do in its Notion page (D2-123):
    "Studio: host, client e server MCP…", "Build: piccolo server MCP"."""

    text: str = Field(min_length=1)
    done: bool = False


class Task(BaseModel):
    """One row of the Notion Tasks database, with only the fields planning needs.

    ``status`` is a closed set (the four options of the Notion Status property),
    so a page with an unknown or empty status is refused, never guessed.
    ``duration_minutes`` is Notion's "Estimated Time" and must be positive.
    """

    id: str
    title: str = Field(min_length=1)
    area: Optional[str] = None
    status: Literal["Not Started", "In Progress", "Waiting", "Done"]
    deadline: Optional[date] = None
    duration_minutes: Optional[int] = Field(default=None, gt=0)
    priority: Optional[str] = None
    next_action: bool = False
    # Notion "Ordine": the task's place in its project's roadmap (D2-117).
    order: Optional[float] = None
    # Notion "Earliest Start": no block before this day (D2-123).
    earliest_start: Optional[date] = None
    energy: Optional[str] = None  # Notion "Energy Level": High Focus, Medium, Low, Admin (D2-126)
    # The to-dos of the task's page and its "Obiettivo:" line (D2-123), read
    # only for the tasks of her projects.
    steps: list[Step] = []
    goal: Optional[str] = None


class Project(BaseModel):
    """One row of the Notion "Projects & Goals" database (D2-056).

    ``type`` separates a project (something she finishes) from a goal on a
    horizon (1 year, 3 years, 10 years): the levels Dani plans from.
    """

    id: str
    name: str = Field(min_length=1)
    type: Optional[Literal["Project", "1-Year Goal", "3-Year Goal", "10-Year Vision"]] = None
    area: Optional[str] = None
    status: Optional[Literal["Active", "Planning", "Paused", "Done", "Missed"]] = None
    due: Optional[date] = None
    target: str = ""
    notes: str = ""


class Event(BaseModel):
    """One occurrence of a calendar event, in Amsterdam time.

    A repeating event becomes one Event per occurrence in the window we read,
    so a weekly lesson shows up every week. ``all_day`` events have no clock
    time: they are shown but they do not block study time.
    """

    calendar: str
    title: str
    start: datetime
    end: datetime
    all_day: bool = False
    # The iCal UID. A repeating event has one UID for all its occurrences, so
    # one occurrence is identified by UID + start (see ``key``).
    uid: str = ""
    # Filled only when the event was read through the Calendar API (not iCal):
    # the id of this occurrence and of its calendar, needed to change it.
    api_id: str = ""
    calendar_id: str = ""

    @property
    def key(self):
        """Identify this single occurrence: the UID (or the title when the feed
        gave none) plus the start time."""
        return f"{self.uid or self.title}|{self.start.isoformat()}"

    @model_validator(mode="after")
    def _end_after_start(self):
        if self.end <= self.start:
            raise ValueError("event end must be after its start")
        return self
