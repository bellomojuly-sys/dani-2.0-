"""D2-071: a plan she reads in one look and confirms once.

Before, a plan from the chat (D2-059) came as one card per block, each with
its own Conferma: with 15-20 blocks it was unreadable and her appointments
were not in it. Now a plan is one PlanProposal:

  - one message, day by day: every event of the day (lessons, shifts,
    appointments, gym) and the new blocks marked with 🆕;
  - on top, a verdict computed by code, never by the model: "Tranquilla,
    riesci a fare tutto" only when no block of the plan has a warning and the
    forecast (D2-065) has no deadline at risk or past; otherwise what is wrong;
  - one "Conferma tutto" that creates every block (server.py).

D2-074: the model's reasoning (what is behind, where to focus and why, what
slips) used to be cut to 300 characters on one line at the bottom, so the part
that makes a plan a plan never reached her. Now it opens the message, whole,
with its lines kept; when the message is too long the day list is cut instead.

Pure functions: the same blocks, events and forecast always give the same text.
"""

from datetime import datetime

from pydantic import BaseModel

from forecast import _hours
from propose import BlockProposal

WEEKDAYS = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]
TITLE_CHARS = 32
REASONING_CHARS = 2000  # the reasoning never takes the whole message: the days still show
MESSAGE_CHARS = 3800  # Telegram refuses a message over 4096 characters
CUT_DAYS = "… (il resto del piano lo vedi nell'app)"


class OldBlock(BaseModel):
    """A study block the week review found old (D2-080): removed with the same yes."""

    key: str
    title: str
    start: datetime


class PlanProposal(BaseModel):
    """A whole plan waiting for one yes."""

    kind: str = "plan"
    id: str
    blocks: list[BlockProposal]
    fine: bool
    verdict: str
    remove: list[OldBlock] = []


def describe_removal(old):
    """One short line for the old blocks the same Conferma tutto removes (D2-088: a count,
    the days and their task codes, instead of every title)."""
    if not old:
        return ""
    from week_review import codes

    days = sorted(block.start.date() for block in old)
    when = f"{days[0].day}/{days[0].month}" if days[0] == days[-1] else \
        f"{days[0].day}–{days[-1].day}/{days[-1].month}" if days[0].month == days[-1].month else \
        f"{days[0].day}/{days[0].month}–{days[-1].day}/{days[-1].month}"
    names = sorted(set().union(*(codes(block.title) for block in old)))
    what = ", ".join(names) if names else "; ".join(short_title(block.title) for block in old)
    count = "1 blocco vecchio" if len(old) == 1 else f"{len(old)} blocchi vecchi"
    return f"Tolgo {count} ({when}): {what}."


def short_title(title, limit=TITLE_CHARS):
    """A title that fits one line on the phone."""
    title = " ".join(title.split())
    return title if len(title) <= limit else title[: limit - 1].rstrip() + "…"


def verdict(blocks, forecast_rows, forecast_error=None):
    """(fine, sentence): the code's answer to "do I manage everything?"."""
    problems = []
    flagged = sum(1 for block in blocks if block.warnings)
    if flagged:
        problems.append(f"{flagged} {'blocco ha' if flagged == 1 else 'blocchi hanno'} un problema (segnato ⚠)")
    for row in forecast_rows:
        what = ", ".join(short_title(title) for title in row["titles"][:2])
        if row["status"] == "scaduta":
            problems.append(f"{what} è già scaduto")
        elif row["status"] == "a rischio":
            problems.append(f"entro il {row['deadline'][8:10]}/{row['deadline'][5:7]} ({what}) "
                            f"mancano {_hours(row['missing_minutes'])}")
    if problems:
        return False, "⚠️ Attenta: " + "; ".join(problems) + "."
    if forecast_error:
        return True, "✅ Il piano non ha conflitti (le scadenze non le ho potute controllare)."
    return True, "✅ Tranquilla, riesci a fare tutto."


def _day_label(day):
    return f"{WEEKDAYS[day.weekday()]} {day.day}/{day.month}"


PART_CHARS = 240  # each of the three lines stays short on a phone (D2-088)
LABELS = (("focus", "Questa settimana"), ("slips", "Slitta"), ("done", "Fatto"))


def _one_line(text, limit=PART_CHARS):
    text = " ".join(str(text).split()).rstrip(".")
    if len(text) > limit:
        text = text[: limit - 1].rsplit(" ", 1)[0] + "…"
    return text


def _says_nothing(text):
    """A "done" that says nothing was closed is left out, not shown as noise."""
    return text.strip().casefold().startswith(("niente", "nulla", "nessun"))


def plan_reasoning(arguments, text=""):
    """The few lines she reads first.

    D2-088: the model fills three short fields (focus, slips, done) and code lays
    them out the same way every time — "Questa settimana: …", "Slitta: …", "Fatto: …" —
    each on one line and cut at PART_CHARS. Before (D2-074) it wrote a free
    paragraph, long and different every time. An old free ``reasoning``, or else
    the model's text, is still accepted. A plan without any reason is refused
    (ValueError): blocks alone are the list without logic she complained about.
    """
    arguments = arguments if isinstance(arguments, dict) else {}
    parts = [f"{label}: {_one_line(arguments[key])}." for key, label in LABELS
             if isinstance(arguments.get(key), str) and arguments[key].strip()
             and not (key == "done" and _says_nothing(arguments[key]))]
    if parts:
        return "\n".join(parts)
    raw = arguments.get("reasoning")
    if not isinstance(raw, str) or not raw.strip():
        raw = text or ""
    lines = [" ".join(line.split()) for line in raw.strip().splitlines()]
    kept = []
    for line in lines:
        if line or (kept and kept[-1]):
            kept.append(line)
    reasoning = "\n".join(kept).strip()
    if not reasoning:
        raise ValueError("il piano non spiega il perché (manca il ragionamento)")
    if len(reasoning) > REASONING_CHARS:
        reasoning = reasoning[: REASONING_CHARS - 1].rstrip() + "…"
    return reasoning


def describe_plan(blocks, events, verdict_line, reasoning=""):
    """The whole plan as one message: reasoning, verdict, then each day of the plan."""
    days = sorted({block.start.date() for block in blocks})
    head = ([reasoning, ""] if reasoning else []) + [verdict_line]
    lines = []
    for day in days:
        lines += ["", _day_label(day)]
        whole_day = [event for event in events if event.all_day and event.start.date() <= day < event.end.date()]
        lines += [f"tutto il giorno · {short_title(event.title)}" for event in whole_day]
        rows = [(event.start, f"{event.start:%H:%M}–{event.end:%H:%M} {short_title(event.title)}", [])
                for event in events if not event.all_day and event.start.date() == day]
        rows += [(block.start, f"{block.start:%H:%M}–{block.end:%H:%M} 🆕 {short_title(block.title)}", block.warnings)
                 for block in blocks if block.start.date() == day]
        for _, line, warnings in sorted(rows, key=lambda row: row[0]):
            lines.append(line)
            lines += [f"   ⚠ {warning}" for warning in warnings]
    text = "\n".join(head + lines)
    if len(text) <= MESSAGE_CHARS:
        return text
    # Too long for one Telegram message: keep the reasoning and the verdict whole,
    # keep as many day lines as fit, and say where the rest is.
    # Three line breaks join head, the kept lines, the empty line and CUT_DAYS (D2-130: it was 2).
    room = MESSAGE_CHARS - len("\n".join(head)) - len(CUT_DAYS) - 3
    kept = []
    for line in lines:
        if len("\n".join(kept + [line])) > room:
            break
        kept.append(line)
    return "\n".join(head + kept + ["", CUT_DAYS])
