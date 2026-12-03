"""How long a task really took (D2-121, her 3 Dec).

"Quando segno fatto mi deve chiedere quanto tempo ci hai messo, così impara":
the estimates in Notion are guesses. When she marks a task Done, Dani asks
"quanto ci hai messo?" (app and Telegram) and saves the answer in the task's
"Actual Time" (minutes, the property already in her Tasks database).

``parse_minutes`` turns her answer into minutes. It is a pure function, so
every way she may say it is a test. An answer it cannot read raises
ValueError: nothing is saved on a guess.
"""

import re

MIN_MINUTES = 5
MAX_MINUTES = 16 * 60  # more than this in one task is a typo, not a measure
# A bare number up to this is hours ("3" → 3 h); above it, minutes ("90").
BARE_HOURS_UP_TO = 12

_WORDS = [
    (r"\bun[' ]?ora e mezz[ao]\b", 90),
    (r"\bmezz[' ]?ora\b", 30),
    (r"\bun[' ]?ora\b", 60),
]
_HOURS = r"(?:h|ore|ora)"
_MINS = r"(?:m|min|minuti|minuto)"


def parse_minutes(text):
    """Minutes from her answer: "2 ore", "2h", "1h30", "1 ora e 20", "1:30",
    "1,5 ore", "90 min", "mezz'ora", "un'ora e mezza", "3" (hours), "90"
    (minutes). Raises ValueError when there is no duration in it or it is
    outside MIN_MINUTES..MAX_MINUTES."""
    said = " ".join((text or "").casefold().split())
    minutes = None
    for pattern, value in _WORDS:
        if re.search(pattern, said):
            minutes = value
            break
    if minutes is None:
        found = re.search(rf"(\d+)[.,](\d+)\s*{_HOURS}(?![a-z])", said)
        if found:
            minutes = round(float(f"{found[1]}.{found[2]}") * 60)
    if minutes is None:
        found = re.search(rf"(\d+)\s*{_HOURS}(?![a-z])(?:\s*e)?\s*(?:(\d+)\s*(?:{_MINS}\b)?)?", said)
        if found:
            minutes = int(found[1]) * 60 + int(found[2] or 0)
    if minutes is None:
        found = re.search(r"\b(\d{1,2}):(\d{2})\b", said)
        if found:
            minutes = int(found[1]) * 60 + int(found[2])
    if minutes is None:
        found = re.search(rf"(\d+)\s*{_MINS}\b", said)
        if found:
            minutes = int(found[1])
    if minutes is None:
        found = re.fullmatch(r"(\d+)", said)
        if found:
            number = int(found[1])
            minutes = number * 60 if number <= BARE_HOURS_UP_TO else number
    if minutes is None:
        raise ValueError(f"non trovo una durata in {text!r}")
    if not MIN_MINUTES <= minutes <= MAX_MINUTES:
        raise ValueError(f"{minutes} minuti non è una durata possibile per un task")
    return minutes


def say_minutes(minutes):
    """'2 h', '1 h 30', '45 min' — how the answer is said back to her."""
    hours, rest = divmod(minutes, 60)
    if not hours:
        return f"{rest} min"
    return f"{hours} h" + (f" {rest:02d}" if rest else "")


# --- D2-122: the estimates learn ------------------------------------------------

MIN_SAMPLES = 2  # one task is an accident; two start to say something
RATIO_BOUNDS = (0.5, 3.0)  # a ratio outside this is more likely a typo than a habit


def ratios(samples, project_of):
    """Real / estimated per project, from her Done tasks with both times.

    ``samples`` are {"title", "estimated", "actual"} (minutes);
    ``project_of(title)`` names the project (planner.project_of). A project
    with fewer than MIN_SAMPLES samples gets no ratio (its estimates stay as
    she wrote them); a ratio is kept inside RATIO_BOUNDS.
    """
    totals = {}
    for sample in samples:
        project = project_of(sample["title"])
        if project is None or not sample.get("estimated") or not sample.get("actual"):
            continue
        estimated, actual, count = totals.get(project, (0, 0, 0))
        totals[project] = (estimated + sample["estimated"], actual + sample["actual"], count + 1)
    low, high = RATIO_BOUNDS
    return {project: round(min(high, max(low, actual / estimated)), 2)
            for project, (estimated, actual, count) in totals.items() if count >= MIN_SAMPLES}
