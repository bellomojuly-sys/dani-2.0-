"""D2-147: the history of her cycles, for her gynaecologist.

Her 15 Dec: with the IUD she does not always notice the start, and she talks
about it with her gynaecologist: she wants every cycle kept (expected start,
real start, days late, length), the averages and a chart. Her 16 Dec: she had
to type the same dates again and again ("non ha senso"), so the history lives
in the memory store (Supabase ``kv``, key ``cycle_history``) and survives
every restart; without a memory store it lives in this process only.

One entry per real start:
  - ``start``     the day it really started (confirmed);
  - ``expected``  the day Dani expected it, when Dani knew one (None for a
                  past cycle she adds by hand);
  - ``end``       the last day of the period, when she says it (optional).

From the sorted entries come the numbers of each cycle: days late
(start − expected), the cycle length (next start − start: the last cycle has
none yet) and the period length (end − start + 1).
"""

import threading
from datetime import date, timedelta

from pydantic import BaseModel, ValidationError, model_validator

from memory_store import read_json, write_json

KV_KEY = "cycle_history"
MAX_PERIOD_DAYS = 15  # an "end" later than this is a typing mistake, not a period


class CycleEntry(BaseModel):
    start: date
    expected: date | None = None
    end: date | None = None

    @model_validator(mode="after")
    def _end_after_start(self):
        if self.end is not None:
            if self.end < self.start:
                raise ValueError("la fine viene prima dell'inizio")
            if (self.end - self.start).days + 1 > MAX_PERIOD_DAYS:
                raise ValueError(f"un ciclo mestruale di più di {MAX_PERIOD_DAYS} giorni: controlla le date")
        return self


def expected_start(old, day):
    """The start Dani expected for a period that really started on ``day``, from the cycle
    settings before it (``old``: cycle.CycleSettings or None). Not confirmed: the date she
    had set as expected. Confirmed: the cycle start nearest to ``day``, one length or more on."""
    if old is None:
        return None
    if not old.confirmed:
        return old.start
    if day <= old.start:
        return None
    cycles = max(1, round((day - old.start).days / old.cycle_length))
    return old.start + timedelta(days=cycles * old.cycle_length)


# The limits of cycle.CycleSettings: an average outside them is not used.
CYCLE_LIMITS, PERIOD_LIMITS = (20, 45), (2, 10)


def lengths_from(averages):
    """Her 16 Dec: the averages of the history become her cycle settings.
    {"cycle_length"?, "period_length"?}, rounded half up; a missing or impossible average is left out."""
    found = {}
    for field, name, (low, high) in (("length", "cycle_length", CYCLE_LIMITS), ("period_days", "period_length", PERIOD_LIMITS)):
        value = averages.get(field)
        if value is not None and low <= int(value + 0.5) <= high:
            found[name] = int(value + 0.5)
    return found


def _first_error(problem):
    return problem.errors()[0]["msg"].removeprefix("Value error, ")


def describe(entries):
    """The table and the averages: {"cycles": [...], "averages": {...}}, oldest first."""
    entries = sorted(entries, key=lambda e: e.start)
    cycles = []
    for n, entry in enumerate(entries):
        following = entries[n + 1] if n + 1 < len(entries) else None
        cycles.append({
            "start": entry.start.isoformat(),
            "expected": entry.expected and entry.expected.isoformat(),
            "end": entry.end and entry.end.isoformat(),
            "late_days": (entry.start - entry.expected).days if entry.expected else None,
            "length": (following.start - entry.start).days if following else None,
            "period_days": (entry.end - entry.start).days + 1 if entry.end else None,
        })

    def mean(field):
        values = [c[field] for c in cycles if c[field] is not None]
        return round(sum(values) / len(values), 1) if values else None

    return {"cycles": cycles, "averages": {
        "length": mean("length"), "period_days": mean("period_days"), "late_days": mean("late_days"),
        "count": len(cycles), "finished": sum(1 for c in cycles if c["length"] is not None)}}


class CycleHistory:
    """``memory`` is a memory_store.Memory (get, put) or None."""

    def __init__(self, memory=None):
        self.memory = memory
        self.local = []
        self.lock = threading.Lock()

    def entries(self):
        if self.memory is None:
            return list(self.local)
        rows = read_json(self.memory, KV_KEY) or []
        return [CycleEntry.model_validate(row) for row in rows]

    def _save(self, entries):
        entries = sorted(entries, key=lambda e: e.start)
        if self.memory is None:
            self.local = entries
        else:
            write_json(self.memory, KV_KEY, [e.model_dump(mode="json") for e in entries])

    def started(self, day, expected=None):
        """A confirmed start ("È iniziato oggi", or a confirmed date in Settings).
        The same day twice adds one entry; a known expected date is kept."""
        with self.lock:
            entries = self.entries()
            same = next((e for e in entries if e.start == day), None)
            if same is None:
                entries.append(CycleEntry(start=day, expected=expected))
            elif same.expected is None and expected is not None:
                same.expected = expected
            else:
                return describe(entries)
            self._save(entries)
            return describe(entries)

    def add(self, start, end=None):
        """A past cycle she types by hand (start, optional end); ValueError for wrong dates.
        A start already there gets the end."""
        try:
            entry = CycleEntry(start=start, end=end or None)
        except ValidationError as problem:
            raise ValueError(_first_error(problem)) from None
        with self.lock:
            entries = self.entries()
            same = next((e for e in entries if e.start == entry.start), None)
            if same is None:
                entries.append(entry)
            elif entry.end is not None:
                same.end = entry.end
            self._save(entries)
            return describe(entries)

    def ended(self, start, end):
        """The last day of the period that started on ``start``; KeyError when there is no such cycle."""
        with self.lock:
            entries = self.entries()
            same = next((e for e in entries if e.start == start), None)
            if same is None:
                raise KeyError(start.isoformat())
            try:
                checked = CycleEntry(start=same.start, expected=same.expected, end=end)
            except ValidationError as problem:
                raise ValueError(_first_error(problem)) from None
            same.end = checked.end
            self._save(entries)
            return describe(entries)

    def remove(self, start):
        """Delete one cycle (a typing mistake); KeyError when it is not there."""
        with self.lock:
            entries = self.entries()
            kept = [e for e in entries if e.start != start]
            if len(kept) == len(entries):
                raise KeyError(start.isoformat())
            self._save(kept)
            return describe(kept)
