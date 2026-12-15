"""D2-130: what Dani says after "ho finito X", and nothing more.

Her 7 Dec: "le ho detto sì, ho finito tutta la prima fase, e mi ha rimandato il
programma di tutta la settimana". Her answers of 15 Dec (Pratica) say what
she expects instead:

  1. a block of X still in today's calendar later on → "Alle 15:00 avevi
     ancora X: hai finito anche quello?". A block of the same project can be
     another sub-phase (D2-123), so Dani asks, it does not guess. Her yes
     removes that block.
  2. at least FREE_MINUTES free for the rest of today (her day rules,
     planner.free_slots: 20:00, or 16:00 on a shift day) → "Hai N ore libere
     oggi, vuoi anticipare Y?", Y the first open task of her priority order.
  3. her yes (option A, "è importante che me lo tolga poi dagli altri giorni")
     moves Y's next future block into today's first free slot, so the later
     day loses it. When the slot is shorter, a block of the slot's length is
     created today and the later block is shortened by the same amount. When Y
     has no future block, a new block is created today.

Pure functions: the same tasks, events and clock always give the same
question. The writes happen in server.py, only after her yes.
"""

from datetime import datetime, timedelta
from typing import Optional

from pydantic import BaseModel

from planner import free_slots, on_quarter
from propose import AMSTERDAM
from week_review import STUDY_CALENDAR, covers

FREE_MINUTES = 30  # her 15 Dec: "30 min"
NEW_BLOCK_MINUTES = 120  # a new block for a task without blocks is at most 2 h, like the planner's


class LaterBlockQuestion(BaseModel):
    """"Hai finito anche quello?" — waiting for her yes to remove the block."""

    kind: str = "free_block"
    id: str
    task_title: str
    event_key: str
    title: str
    start: datetime
    end: datetime


class AnticipateProposal(BaseModel):
    """"Vuoi anticipare Y?" — waiting for her yes to put Y in today's free time.

    ``move_key`` is Y's next future block: moved whole to today when
    ``shorten_to`` is None, otherwise left on its day and shortened to end at
    ``shorten_to``, while a new block of ``start``–``end`` is created today.
    Without ``move_key`` only the new block is created."""

    kind: str = "anticipate"
    id: str
    task_id: str
    title: str
    start: datetime
    end: datetime
    move_key: Optional[str] = None
    old_start: Optional[datetime] = None
    old_end: Optional[datetime] = None
    shorten_to: Optional[datetime] = None


def _study(event):
    return event.calendar.casefold() == STUDY_CALENDAR and not event.all_day


def later_block_today(task, events, now):
    """The first study block of ``task`` that starts later today, or None."""
    today = now.astimezone(AMSTERDAM).date()
    later = sorted((event for event in events
                    if _study(event) and event.start.date() == today and event.start >= now and covers(event, task)),
                   key=lambda event: event.start)
    return later[0] if later else None


def free_today(events, now):
    """Today's free slots from now on, by her day rules, each at least FREE_MINUTES long."""
    today = now.astimezone(AMSTERDAM).date()
    from_now = on_quarter(now.astimezone(AMSTERDAM))
    slots = []
    for start, end in free_slots(today, [event for event in events if event.start.date() == today]):
        start = max(start, from_now)
        if end - start >= timedelta(minutes=FREE_MINUTES):
            slots.append((start, end))
    return slots


def say_hours(minutes):
    """30 → "30 minuti", 60 → "1 ora", 150 → "2 ore e mezza" (quarter hours as minutes)."""
    hours, rest = divmod(int(minutes), 60)
    if hours == 0:
        return f"{rest} minuti"
    text = "1 ora" if hours == 1 else f"{hours} ore"
    if rest == 30:
        return text + " e mezza"
    return text + (f" e {rest} minuti" if rest else "")


def next_task(tasks, skip_ids):
    """The first task of her priority order that is not among ``skip_ids``."""
    return next((task for task in tasks if task.id not in skip_ids), None)


def build_anticipate(task, events, now, proposal_id):
    """The proposal for "vuoi anticipare ``task``?", or None when today has no free time."""
    slots = free_today(events, now)
    if not slots:
        return None
    slot_start, slot_end = slots[0]
    room = slot_end - slot_start
    today = slot_start.date()
    future = sorted((event for event in events
                     if _study(event) and event.start.date() > today and covers(event, task)),
                    key=lambda event: event.start)
    if not future:
        length = min(room, timedelta(minutes=NEW_BLOCK_MINUTES))
        return AnticipateProposal(id=proposal_id, task_id=task.id, title=task.title,
                                  start=slot_start, end=slot_start + length)
    block = future[0]
    length = block.end - block.start
    base = dict(id=proposal_id, task_id=task.id, title=block.title, start=slot_start,
                move_key=block.key, old_start=block.start, old_end=block.end)
    if length <= room:
        return AnticipateProposal(**base, end=slot_start + length)
    return AnticipateProposal(**base, end=slot_end, shorten_to=block.end - room)


def free_minutes(events, now):
    return sum(int((end - start).total_seconds() // 60) for start, end in free_today(events, now))


def ask_later_block(question):
    return f"Alle {question.start:%H:%M} avevi ancora «{question.title}»: hai finito anche quello?"


def ask_anticipate(minutes, task_title):
    return f"Oggi hai ancora {say_hours(minutes)} di tempo libero: vuoi anticipare «{task_title}»?"


def describe_anticipate(proposal):
    """What her yes did, in one line."""
    when = f"oggi {proposal.start:%H:%M}–{proposal.end:%H:%M}"
    if proposal.move_key is None:
        return f"Fatto: «{proposal.title}» {when}."
    day = f"{proposal.old_start.day}/{proposal.old_start.month}"
    if proposal.shorten_to is None:
        return f"Fatto: «{proposal.title}» spostato a {when}, tolto dal {day}."
    return f"Fatto: «{proposal.title}» {when}; il blocco del {day} ora finisce alle {proposal.shorten_to:%H:%M}."
