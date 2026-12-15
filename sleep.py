"""D2-134: the hours she slept last night, set with a slider on "Oggi".

Each save is a daily value in Supabase ``measures`` (Decision Log D2-133):
name ``sleep_hours``, source ``app`` (Fitbit writes its own ``sleep_hours``
with source ``fitbit``, so the two never overwrite each other). ``measures``
keeps one value per day, name and source: a second save the same day replaces
the first.

The day's cycle phase is saved with it, so the "Salute" page can show sleep by
phase. ``measures.value`` is a number, so the phase is kept as its place in
``PHASES`` (1 = mestruale … 5 = in arrivo) under the name ``cycle_phase``:
one value a day, replaced like the hours. No cycle set → no phase saved.

Without a memory store the values live in this process only (demo, tests).
"""

from pydantic import BaseModel, Field, ValidationError

HOURS_NAME = "sleep_hours"
PHASE_NAME = "cycle_phase"
SOURCE = "app"
PHASES = ("mestruale", "follicolare", "ovulatoria", "luteale", "in arrivo")
MAX_HOURS = 16


class SleepEntry(BaseModel):
    hours: float = Field(ge=0, le=MAX_HOURS)


class Sleep:
    """``memory`` is a memory_store.Memory (put_measure, measures) or None."""

    def __init__(self, memory=None):
        self.memory = memory
        self.local = {}  # (day, name) -> value, when there is no memory store

    def _put(self, day, name, value):
        if self.memory is None:
            self.local[(day, name)] = value
        else:
            self.memory.put_measure(day, name, value, SOURCE)

    def save(self, day, hours, phase=None):
        """Save last night's hours for ``day`` with the day's phase; ValueError when out of range."""
        if isinstance(hours, bool):
            raise ValueError("le ore devono essere un numero")
        try:
            entry = SleepEntry(hours=hours)
        except ValidationError:
            raise ValueError(f"le ore dormite vanno da 0 a {MAX_HOURS}") from None
        self._put(day, HOURS_NAME, entry.hours)
        if phase in PHASES:
            self._put(day, PHASE_NAME, PHASES.index(phase) + 1)
        return self.status(day)

    def status(self, day):
        """{"today", "hours", "phase"}: what was saved for ``day``, None where nothing was."""
        if self.memory is None:
            values = {name: value for (when, name), value in self.local.items() if when == day}
        else:
            values = {row["name"]: float(row["value"]) for row in self.memory.measures(day)
                      if str(row["day"])[:10] == day.isoformat() and row.get("source") == SOURCE
                      and row["name"] in (HOURS_NAME, PHASE_NAME)}
        place = values.get(PHASE_NAME)
        phase = PHASES[int(place) - 1] if place and 1 <= int(place) <= len(PHASES) else None
        return {"today": day.isoformat(), "hours": values.get(HOURS_NAME), "phase": phase}
