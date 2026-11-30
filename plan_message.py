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
    """The line that says which old blocks the same Conferma tutto removes."""
    if not old:
        return ""
    return "Tolgo i blocchi vecchi: " + "; ".join(
        f"{short_title(block.title)} ({WEEKDAYS[block.start.weekday()]} {block.start.day}/{block.start.month})"
        for block in old) + "."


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


def plan_reasoning(arguments, text=""):
    """The reasoning she reads first: the tool's ``reasoning``, else the model's text.

    A plan without any reason is refused (ValueError): blocks alone are exactly
    the list without logic she complained about. Lines are kept, blank runs
    become one blank line, and an over-long reasoning is cut at REASONING_CHARS.
    """
    raw = arguments.get("reasoning") if isinstance(arguments, dict) else None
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
    room = MESSAGE_CHARS - len("\n".join(head)) - len(CUT_DAYS) - 2
    kept = []
    for line in lines:
        if len("\n".join(kept + [line])) > room:
            break
        kept.append(line)
    return "\n".join(head + kept + ["", CUT_DAYS])
