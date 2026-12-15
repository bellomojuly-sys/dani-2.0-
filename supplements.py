"""D2-137: her supplements, one tick a day each.

Today she takes only creatine; more come after her blood tests. She adds a
supplement by name and the model picks an icon for it: one name from a fixed
list of Lucide icons (her 15 Dec: "non voglio l'emoji, voglio proprio
un'icona"), checked with pydantic. An invalid answer, a failed call or no
model at all gives the plain default icon: adding a supplement never fails because of the icon.

The list (name, icon, added date, optional time of day) is kept in the
memory store's key-value table (Supabase ``kv``), so it survives a restart;
without a memory store it lives in this process only. Each tick is a daily
value in Supabase ``measures`` (Decision Log D2-133): name
``supplement:<name>``, value 1 when taken, 0 when she takes the tick back,
source ``app``. ``measures`` keeps one value per day, name and source, so a
second tick the same day replaces the first.
"""

import json
import re
import threading
from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator

from memory_store import read_json, write_json

DEFAULT_ICON = "pill"
KV_KEY = "supplements"
MEASURE_PREFIX = "supplement:"
SOURCE = "app"
TIME = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

# Lucide icon names the front-end draws as inline SVG, with the hint the model reads.
ICON_HINTS = {
    "pill": "a generic supplement",
    "capsule": "capsules, softgels",
    "tablets": "tablets, multivitamins",
    "dumbbell": "creatine, protein, sport",
    "droplet": "iron, drops",
    "fish": "omega 3, fish oil",
    "sun": "vitamin D",
    "leaf": "herbal, plant extracts, ashwagandha",
    "bone": "calcium",
    "zap": "magnesium, energy",
    "heart": "heart health, CoQ10",
    "brain": "focus, memory, B12",
    "moon": "sleep, melatonin",
    "flask": "a lab-made compound, amino acids",
    "milk": "collagen, whey, powders in milk",
    "citrus": "vitamin C",
}
ICONS = tuple(ICON_HINTS)
IconName = Literal[ICONS]


class IconAnswer(BaseModel):
    icon: IconName


def icon_messages(name):
    hints = "\n".join(f"- {icon}: {hint}" for icon, hint in ICON_HINTS.items())
    return [
        {"role": "system", "content": (
            "You choose an icon for a food supplement in a health app. Answer only with JSON "
            '{"icon": "<name>"}, where <name> is exactly one of these icon names:\n' + hints)},
        {"role": "user", "content": name},
    ]


def ask_icon(client, name, model="deepseek-flash"):
    """One model call; the checked icon name, or ValueError."""
    response = client.chat.completions.create(model=model, messages=icon_messages(name),
                                              response_format={"type": "json_object"})
    content = response.choices[0].message.content or ""
    try:
        data = json.loads(content)
    except ValueError:
        raise ValueError("the model did not answer with JSON") from None
    try:
        return IconAnswer.model_validate(data).icon
    except ValidationError as problem:
        raise ValueError(f"invalid icon answer: {problem.errors()[0]['msg']}") from None


def pick_icon(client, name):
    """The model's icon name, or the default icon when there is no client or the answer is wrong."""
    if client is None:
        return DEFAULT_ICON
    try:
        return ask_icon(client, name)
    except Exception as failure:  # the icon never blocks adding a supplement
        print(f"supplement icon: {failure}")
        return DEFAULT_ICON


class Supplement(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    icon: IconName = DEFAULT_ICON
    added: date
    time: str | None = None  # "HH:MM", when she takes it

    @field_validator("icon", mode="before")
    @classmethod
    def known_icon(cls, value):
        return value if value in ICONS else DEFAULT_ICON  # an old or edited row never breaks the list

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        value = " ".join(value.split())
        if not value:
            raise ValueError("the name is empty")
        return value

    @field_validator("time")
    @classmethod
    def valid_time(cls, value):
        if value in (None, ""):
            return None
        if not TIME.match(value):
            raise ValueError(f"{value!r} is not a time HH:MM")
        return value


def measure_name(name):
    return MEASURE_PREFIX + " ".join(name.split()).casefold()


class Supplements:
    """The list and today's ticks. ``memory`` is a memory_store.Memory (get,
    put, put_measure, measures) or None: then this process keeps everything."""

    def __init__(self, memory=None, client=None):
        self.memory, self.client = memory, client
        self.local = []      # the list when there is no memory store
        self.local_ticks = {}  # (day, measure name) -> value, when there is no memory store
        self.lock = threading.Lock()

    # --- the list ------------------------------------------------------------------
    def items(self):
        if self.memory is None:
            return list(self.local)
        rows = read_json(self.memory, KV_KEY) or []
        return [Supplement.model_validate(row) for row in rows]

    def _save(self, items):
        if self.memory is None:
            self.local = list(items)
        else:
            write_json(self.memory, KV_KEY, [item.model_dump(mode="json") for item in items])

    def find(self, name):
        wanted = " ".join(name.split()).casefold()
        return next((item for item in self.items() if item.name.casefold() == wanted), None)

    def add(self, name, today, time=None):
        """Add one; ValueError for an empty name, a duplicate or a wrong time."""
        try:  # name and time are checked before the model is asked
            draft = Supplement(name=name or "", added=today, time=time)
        except ValidationError as problem:
            raise ValueError(problem.errors()[0]["msg"].removeprefix("Value error, ")) from None
        with self.lock:
            items = self.items()
            if any(item.name.casefold() == draft.name.casefold() for item in items):
                raise ValueError(f"{draft.name} è già nella lista")
            draft.icon = pick_icon(self.client, draft.name)
            items.append(draft)
            self._save(items)
        return draft

    def remove(self, name):
        """Remove one; KeyError when it is not in the list. Its past ticks stay in measures."""
        with self.lock:
            items = self.items()
            kept = [item for item in items if item.name.casefold() != " ".join(name.split()).casefold()]
            if len(kept) == len(items):
                raise KeyError(name)
            self._save(kept)

    # --- the ticks -----------------------------------------------------------------
    def tick(self, name, day, taken=True):
        """Taken (1) or not (0) on that day; one value a day: a second tick replaces the first."""
        item = self.find(name)
        if item is None:
            raise KeyError(name)
        value = 1 if taken else 0
        if self.memory is None:
            self.local_ticks[(day, measure_name(item.name))] = value
        else:
            self.memory.put_measure(day, measure_name(item.name), value, SOURCE)
        return item

    def taken_on(self, day):
        """The measure names of the supplements ticked (value 1) on that day."""
        if self.memory is None:
            return {name for (when, name), value in self.local_ticks.items() if when == day and value >= 1}
        rows = self.memory.measures(day)
        return {row["name"] for row in rows
                if str(row["day"])[:10] == day.isoformat() and row["name"].startswith(MEASURE_PREFIX)
                and row.get("source", SOURCE) == SOURCE and float(row["value"]) >= 1}

    def status(self, day):
        taken = self.taken_on(day)
        return {
            "today": day.isoformat(),
            "icons": list(ICONS),
            "supplements": [{**item.model_dump(mode="json"), "taken": measure_name(item.name) in taken}
                            for item in self.items()],
        }
