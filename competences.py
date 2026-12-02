"""Competence map (D2-094): where Giulia is today and where she must arrive.

``competences.json`` lists the areas an AI Engineer interview asks about. Each
area has a ``target`` (the level needed to get a part-time AI Engineer
interview, 0-100) and a ``current`` level, measured with open questions and an
exercise without AI. ``current`` is ``null`` until the area is measured: an
unmeasured area is never shown as 0, because 0 would be a measurement.

The file is validated with pydantic before it is used; a broken file raises a
clear ValueError. A measured area may also carry ``subtopics``: one score
0-100 per part of the area (D2-098), shown in the area panel. ``focus`` picks the area to work on now: the first by
priority that is not measured yet or is still below its target.
"""

import json
from datetime import date
from pathlib import Path
from typing import Optional

from pydantic import BaseModel, Field, ValidationError, model_validator

COMPETENCES_FILE = Path(__file__).parent / "competences.json"


class Task(BaseModel):
    title: str = Field(min_length=1)
    done: bool = False


class Course(BaseModel):
    name: str = Field(min_length=1)
    url: Optional[str] = None


class Area(BaseModel):
    id: str = Field(min_length=1)
    name: str = Field(min_length=1)
    priority: int = Field(ge=1)
    target: int = Field(ge=1, le=100)
    current: Optional[int] = Field(default=None, ge=0, le=100)
    measured_on: Optional[date] = None
    subtopics: dict[str, int] = {}
    why: str = Field(min_length=1)
    course: Optional[Course] = None
    tasks: list[Task] = []

    @model_validator(mode="after")
    def measured_has_a_date(self):
        if (self.current is None) != (self.measured_on is None):
            raise ValueError(f"{self.id}: current and measured_on go together")
        if self.subtopics and self.current is None:
            raise ValueError(f"{self.id}: sub-topic scores come from a measurement")
        for name, score in self.subtopics.items():
            if not name.strip() or not 0 <= score <= 100:
                raise ValueError(f"{self.id}: sub-topic {name!r} must have a name and a score 0-100")
        return self

    @property
    def reached(self):
        return self.current is not None and self.current >= self.target


class CompetenceMap(BaseModel):
    goal: str = Field(min_length=1)
    updated: date
    scale: str = Field(min_length=1)
    sources: list[str] = []
    areas: list[Area] = Field(min_length=1)

    @model_validator(mode="after")
    def unique_ids_and_priorities(self):
        ids = [area.id for area in self.areas]
        if len(ids) != len(set(ids)):
            raise ValueError("two areas have the same id")
        priorities = [area.priority for area in self.areas]
        if len(priorities) != len(set(priorities)):
            raise ValueError("two areas have the same priority")
        return self


def load(path=COMPETENCES_FILE):
    """Read and validate the map. A missing or broken file is a ValueError."""
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as problem:
        raise ValueError(f"competences file unreadable: {problem}") from problem
    try:
        return CompetenceMap.model_validate(raw)
    except ValidationError as problem:
        raise ValueError(f"competences file invalid: {problem}") from problem


def focus(competences):
    """The area to work on now, or None when every target is reached."""
    open_areas = [area for area in competences.areas if not area.reached]
    if not open_areas:
        return None
    area = min(open_areas, key=lambda a: a.priority)
    next_task = next((task.title for task in area.tasks if not task.done), None)
    if area.current is None:
        step = "Prima misura il livello di partenza."
    else:
        step = f"Sei a {area.current} su {area.target}: mancano {area.target - area.current} punti."
    return {"id": area.id, "name": area.name, "why": area.why, "step": step, "next_task": next_task}


def summary(competences):
    """What the dashboard page reads: the map, the focus and how much is measured."""
    measured = [area for area in competences.areas if area.current is not None]
    return {
        **competences.model_dump(mode="json"),
        "focus": focus(competences),
        "measured": len(measured),
        "total": len(competences.areas),
    }
