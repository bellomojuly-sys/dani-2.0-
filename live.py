"""Keep Notion tasks and calendar events in memory and say how fresh they are.

The page asks the server every few seconds; the server must not ask Notion
every few seconds (Notion allows about 3 requests per second and the LLM costs
money). So ``Live`` is a small cache:

  - ``refresh`` re-reads a source and records when it happened and whether it
    worked. When a source fails, the last good data stays and the error is
    shown, so the page never goes blank;
  - ``update_priority`` asks the LLM again only when the tasks or Giulia's
    context changed since the last time;
  - ``state`` builds the JSON the page shows, from the cache and the settings.

Every outside piece (the two fetchers, the LLM priority, the clock) is passed
in, so tests use fakes and a fixed time.
"""

import threading
from datetime import datetime, time, timedelta

from cycle import estimate_phase, low_energy_day
from motivation import sentence_for
from dashboard import order_tasks, week_from
from models import Event, Step
from actual_time import ratios as estimate_ratios
import planner
from split import build_split, free_hours, week_facts
from postpone import postponed_tasks
from planner import plan_week, project_of

RECENT_DAYS = 7  # the tasks she closed in the last week are in the chat (D2-084)
LATER_DAYS = 7
STEPS_SECONDS = 300  # D2-123: a task page's sub-phases are read again at most every 5 minutes  # the week after the shown one, read only for the chat (D2-076)
NOT_ASKED = {"ok": False, "reason": "regola: scadenza, etichetta, next action", "priority": None}


def _message(failure):
    """A short error for the page. Our own clients raise RuntimeError/ValueError
    with messages that never contain secrets; anything else shows only its type."""
    if isinstance(failure, (RuntimeError, ValueError)):
        return str(failure)[:300]
    return type(failure).__name__


def _time_already_gone(now):
    """Today up to now (rounded up to the next quarter of an hour) as one busy
    interval, so the planner never proposes a study block in the past."""
    midnight = datetime.combine(now.date(), time.min, tzinfo=now.tzinfo)
    quarters = -(-(now - midnight) // timedelta(minutes=15))  # ceiling division
    until = midnight + quarters * timedelta(minutes=15)
    if until <= midnight:
        return []
    return [Event(calendar="", title="(already past)", start=midnight, end=until)]


class Live:
    def __init__(self, fetch_tasks, fetch_events, prioritize, clock, fetch_recent_done=None, fetch_done_times=None,
                 fetch_steps=None, choose_split=None):
        """fetch_tasks() -> [Task]; fetch_events(start, end) -> [Event];
        fetch_recent_done(since) -> [{"title", "area", "done"}] or None (D2-084);
        fetch_done_times() -> [{"title", "estimated", "actual"}] or None (D2-122);
        fetch_steps(task_id) -> {"steps": [{"text", "done"}], "goal"} or None (D2-123);
        prioritize(tasks, today, context) -> outcome dict (see agent.final_outcome);
        clock() -> the current Amsterdam datetime."""
        self.fetch_tasks = fetch_tasks
        self.fetch_recent_done = fetch_recent_done
        self.recent_done = []  # D2-084: what she closed in the last RECENT_DAYS days
        self.fetch_done_times = fetch_done_times
        self.done_times = []  # D2-122: Done tasks with estimated and real time
        self.fetch_steps = fetch_steps
        self.steps_cache = {}  # D2-123: task id -> (read at, {"steps", "goal"})
        self.fetch_events = fetch_events
        self.prioritize = prioritize
        self.clock = clock
        self.tasks = []
        self.events = []
        self.later_events = []  # the week after the shown one (D2-076)
        # D2-126: day -> she said she is tired (server wires the mood diary in); a tired
        # day is a light day for the planner, like the days of her period.
        self.tired = lambda day: False
        self.horizon_events = []
        self.events_read_at = None
        # D2-127: the week's split of hours chosen by the model, {monday: {"budgets", "reason"}}.
        self.choose_split = choose_split
        self.week_split, self.split_signature, self.split_problems = {}, None, []  # after that, up to the planner's horizon (D2-124): only for the plan
        self.earlier_events = []  # this week before today, for the budgets (D2-092)
        self.outcome = NOT_ASKED
        self.priority_signature = None
        self.sources = {
            "notion": {"ok": None, "at": None, "error": None},
            "calendar": {"ok": None, "at": None, "error": None},
        }
        self.lock = threading.Lock()

    # --- reading the sources -------------------------------------------------

    def _record(self, source, failure=None):
        self.sources[source] = {
            "ok": failure is None,
            "at": self.clock().isoformat(timespec="seconds"),
            "error": None if failure is None else _message(failure),
        }

    def _with_steps(self, task):
        """D2-123: a task of her projects with the sub-phases of its page. Each
        page is read again at most every STEPS_SECONDS; a failed read keeps the
        last good steps (or none)."""
        if self.fetch_steps is None or project_of(task.title) is None:
            return task
        now = self.clock()
        cached = self.steps_cache.get(task.id)
        if cached is None or (now - cached[0]).total_seconds() >= STEPS_SECONDS:
            try:
                self.steps_cache[task.id] = (now, self.fetch_steps(task.id))
            except Exception:
                pass
        cached = self.steps_cache.get(task.id)
        if cached is None:
            return task
        return task.model_copy(update={"steps": [Step(**step) for step in cached[1]["steps"]],
                                       "goal": cached[1].get("goal")})

    def refresh_tasks(self):
        try:
            tasks = self.fetch_tasks()
        except Exception as failure:  # keep the last good tasks, show the error
            with self.lock:
                self._record("notion", failure)
            return False
        recent = None
        if self.fetch_recent_done is not None:
            try:
                recent = self.fetch_recent_done(self.clock().date() - timedelta(days=RECENT_DAYS))
            except Exception:  # context only: keep the last good list, the open tasks still count
                recent = None
        times = None
        if self.fetch_done_times is not None:
            try:
                times = self.fetch_done_times()
            except Exception:  # the estimates keep the last good ratios
                times = None
        tasks = [self._with_steps(task) for task in tasks]
        with self.lock:
            self.tasks = tasks
            if recent is not None:
                self.recent_done = recent
            if times is not None:
                self.done_times = times
            self._record("notion")
        return True

    def refresh_events(self):
        """Read the shown week and the week after in one call (D2-076).

        ``events`` stays the shown week, as every page and check expects;
        ``later_events`` keeps the week after, only so the chat can plan
        toward deadlines just past the shown week.
        """
        today = self.clock().date()
        days = week_from(today)
        week_end = days[-1] + timedelta(days=1)
        monday = today - timedelta(days=today.weekday())
        try:
            # From this Monday: the past days only count toward the week's
            # project budgets (D2-092), they are not shown.
            horizon_end = max(week_end + timedelta(days=LATER_DAYS), monday + timedelta(weeks=planner.HORIZON_WEEKS))
            events = self.fetch_events(monday, horizon_end)
        except Exception as failure:
            with self.lock:
                self._record("calendar", failure)
            return False
        with self.lock:
            self.earlier_events = [event for event in events if event.start.date() < today]
            self.events = [event for event in events if today <= event.start.date() < week_end]
            later_end = week_end + timedelta(days=LATER_DAYS)
            self.later_events = [event for event in events if week_end <= event.start.date() < later_end]
            self.horizon_events = [event for event in events if event.start.date() >= later_end]
            self.events_read_at = self.clock()  # the last good read (a failed one keeps the old events)
            self._record("calendar")
        return True

    def refresh(self, source="all"):
        """Re-read "notion", "calendar" or "all". Unknown names raise ValueError."""
        if source not in ("all", "notion", "calendar"):
            raise ValueError(f"unknown source {source!r}")
        if source in ("all", "notion"):
            self.refresh_tasks()
        if source in ("all", "calendar"):
            self.refresh_events()

    # --- the LLM priority ----------------------------------------------------

    def _signature(self, context):
        """What the priority depends on. Same signature = no new LLM call."""
        rows = sorted(
            (t.id, t.title, str(t.deadline), t.priority, t.status, t.next_action, t.duration_minutes)
            for t in self.tasks
        )
        return (tuple(rows), context.strip())

    def update_priority(self, context, force=False):
        """Ask the LLM only if tasks or context changed (or ``force``). Returns True if it asked."""
        with self.lock:
            signature = self._signature(context)
            if signature == self.priority_signature and not force:
                return False
            tasks = list(self.tasks)
        outcome = self.prioritize(tasks, self.clock().date(), context)
        with self.lock:
            self.outcome = outcome
            self.priority_signature = signature
        return True

    # --- D2-127: the week's split of hours --------------------------------

    def update_split(self, context):
        """Ask the model for the split of every week of the horizon, only when
        what it looks at changed. Returns True if it asked. A failure or an
        invalid week keeps the defaults for that week (``split_problems``)."""
        if self.choose_split is None:
            return False
        today = self.clock().date()
        mondays = sorted({day - timedelta(days=day.weekday()) for day in planner.planning_days(today)})
        with self.lock:
            tasks = list(self.tasks)
            events = [event for event in self.earlier_events + self.events + self.later_events + self.horizon_events
                      if not event.all_day]
        facts = week_facts(mondays, tasks, events)
        signature = (context.strip(), tuple(facts))
        if signature == self.split_signature:
            return False
        free = {monday: free_hours(monday, events) for monday in mondays}
        try:
            chosen, problems = build_split(self.choose_split(context, facts), set(mondays), free)
        except Exception as failure:  # the model or the network: the defaults stay
            chosen, problems = {}, [f"model: {type(failure).__name__}: {failure}"[:200]]
        with self.lock:
            self.week_split, self.split_problems, self.split_signature = chosen, problems, signature
        return True

    # --- looking things up and ticking --------------------------------------

    def find_task(self, task_id):
        return next((task for task in self.tasks if task.id == task_id), None)

    def find_event(self, key):
        return next((event for event in self.events if event.key == key), None)

    def drop_task(self, task_id):
        """Forget a task that was just marked Done, without waiting for Notion.

        The verified priority stays valid without that task (removing a row
        does not change the order of the others), so no new LLM call is made.
        """
        with self.lock:
            context = self.priority_signature[1] if self.priority_signature else None
            was_fresh = context is not None and self.priority_signature == self._signature(context)
            self.tasks = [task for task in self.tasks if task.id != task_id]
            if was_fresh:
                if self.outcome["ok"]:
                    rows = [row for row in self.outcome["priority"] if row["id"] != task_id]
                    self.outcome = {**self.outcome, "priority": rows}
                self.priority_signature = self._signature(context)

    # --- what the page shows -------------------------------------------------

    def state(self, settings):
        """The whole dashboard as plain JSON-ready data."""
        now = self.clock()
        today = now.date()
        days = week_from(today)
        with self.lock:
            tasks, all_events, sources = list(self.tasks), list(self.events), dict(self.sources)
            later = list(self.later_events)
            earlier = list(self.earlier_events)
            horizon = list(self.horizon_events)
            done_times = list(self.done_times)
            recent_done = list(self.recent_done)
            fresh = self.priority_signature == self._signature(settings.context)
            outcome = self.outcome if fresh else NOT_ASKED

        hidden = {entry.key for entry in settings.hidden_events}
        tickable = {name.casefold() for name in settings.tickable_calendars}
        events = [event for event in all_events if event.key not in hidden]
        ordered = order_tasks(tasks, outcome)
        # A task whose block she rejected keeps its place in the list, but the
        # planner stops proposing a block for it (D2-052).
        rejected = set(settings.rejected_blocks)
        plannable = [task for task in ordered if task.id not in rejected]
        # D2-125: "riprogrammala a domani" — not planned before the day she chose.
        plannable = postponed_tasks(plannable, settings.postponed, today)
        # The week by project budgets, Monday to Saturday of this week and the
        # next (D2-092); the past days of this week count toward the budgets.
        week = [event for event in earlier + events + later + horizon if event.key not in hidden]
        # D2-122: how much longer (or shorter) her tasks of each project really take.
        ratios = estimate_ratios(done_times, project_of)
        light_days = {day for day in planner.planning_days(today)
                      if (settings.cycle is not None and low_energy_day(day, settings.cycle)) or self.tired(day)}
        with self.lock:
            split = dict(self.week_split)
        plan = plan_week(plannable, week + _time_already_gone(now), today, ratios=ratios, light_days=light_days,
                         week_budgets={monday: row["budgets"] for monday, row in split.items()})
        reasons = {row["id"]: row["reason"] for row in outcome["priority"]} if outcome["ok"] else {}

        def event_row(event):
            return {
                "key": event.key,
                "calendar": event.calendar,
                "title": event.title,
                "start": event.start.isoformat(),
                "end": event.end.isoformat(),
                "all_day": event.all_day,
                "tickable": event.calendar.casefold() in tickable,
            }

        cycle = None
        if settings.cycle is not None:
            cycle = estimate_phase(today, settings.cycle)
            for field in ("next_start", "phase_start", "phase_end"):
                cycle[field] = cycle[field] and cycle[field].isoformat()

        return {
            "now": now.isoformat(timespec="seconds"),
            "today": today.isoformat(),
            "days": [day.isoformat() for day in days],
            "sources": {**sources, "gmail": {"ok": None, "at": None, "error": "non collegato"}},
            "events": [event_row(event) for event in events],
            "later_events": [event_row(event) for event in later if event.key not in hidden],
            "recent_done": recent_done,
            "blocks": [block.model_dump(mode="json") for block in plan["blocks"]],
            "unplaced": [task.id for task in plan["unplaced"]],
            "estimate_ratios": ratios,
            "light_days": sorted(day.isoformat() for day in light_days),
            "week_hours": [{"week": monday.isoformat(), "hours": dict(row["budgets"]), "reason": row["reason"]}
                           for monday, row in sorted(split.items())],
            "budget_short": [{**row, "week": row["week"].isoformat()} for row in plan["short"]],
            "rejected_blocks": sorted(rejected),
            "tasks": [
                {**task.model_dump(mode="json"), "reason": reasons.get(task.id)} for task in ordered
            ],
            "priority": {"ok": outcome["ok"], "reason": outcome["reason"]},
            "cycle": cycle,
            # D2-133: the sentence of the day on top of the "Oggi" page, the
            # same one the morning message ends with (D2-132).
            "sentence": sentence_for(today),
            "calendars": sorted({event.calendar for event in all_events}),
        }
