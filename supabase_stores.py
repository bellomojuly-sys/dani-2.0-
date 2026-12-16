"""Dani's own data in Supabase, not in Notion (D2-151).

Her 16 Dec: "Chi sono e come pianifico", "Chi è Dani", the mood diary, the
week's focus and the token usage move from Notion to Supabase. Tasks,
projects, the books archive and the parked ideas stay in Notion.

Everything goes in the ``kv`` table that already exists (docs/memory.sql), one
entry per item, so no new table has to be created by hand:

  - ``mood:YYYY-MM-DD``                 one diary day (energy, sleep, note) as JSON;
  - ``focus:YYYY-MM-DD``                the focus of the week starting that Monday;
  - ``usage:YYYY-MM-DD|model|kind``     one token total as JSON;
  - ``page:life`` / ``page:character``  the text of her two pages.

Each store gives the same ``load`` / ``save`` functions the Notion ones gave
(mood.MoodLog, focus.WeekFocus, usage.UsageLog), with the kv key where Notion
had a page id, so those classes do not change.

``import_once`` copies what Notion already holds the first time Dani starts
with Supabase: only keys Supabase does not have yet, and the copy is marked
done (``imported:<name>``) only when the Notion read worked, so a failed read
is tried again at the next start and nothing is ever overwritten.
"""

from datetime import date

from mood import Mood
from usage import UsageRow

MOOD, FOCUS, USAGE, PAGE, IMPORTED = "mood:", "focus:", "usage:", "page:", "imported:"
PAGES = ("life", "character")
MAX_PAGE = 60_000  # characters: a long page, never a whole book


def _day(key, prefix):
    try:
        return date.fromisoformat(key[len(prefix):len(prefix) + 10])
    except ValueError:
        return None


# --- the mood diary ---------------------------------------------------------------
def mood_key(day):
    return f"{MOOD}{day.isoformat()}"


def mood_store(memory):
    """(load, save) for mood.MoodLog. A broken entry is skipped, never guessed."""
    def load(since):
        days = {}
        for key, value in memory.get_prefix(MOOD).items():
            day = _day(key, MOOD)
            if day is None or day < since:
                continue
            try:
                days[day] = (Mood.model_validate_json(value), key)
            except ValueError:
                print(f"diary entry {key} is broken, skipped")
        return days

    def save(day, mood, _key=None):
        key = mood_key(day)
        memory.put(key, mood.model_dump_json())
        return key

    return load, save


# --- the week's focus ---------------------------------------------------------------
def focus_key(monday):
    return f"{FOCUS}{monday.isoformat()}"


def focus_store(memory):
    """(load, save) for focus.WeekFocus."""
    def load(since):
        weeks = {}
        for key, value in memory.get_prefix(FOCUS).items():
            monday = _day(key, FOCUS)
            if monday is not None and monday >= since and value.strip():
                weeks[monday] = (value, key)
        return weeks

    def save(monday, text, _key=None):
        key = focus_key(monday)
        memory.put(key, text)
        return key

    return load, save


# --- the token usage ----------------------------------------------------------------
def usage_key(row):
    return f"{USAGE}{row.day.isoformat()}|{row.model}|{row.kind}"


def usage_store(memory):
    """(load, save) for usage.UsageLog: load(since) -> [(UsageRow, key)]."""
    def load(since):
        rows = []
        for key, value in memory.get_prefix(USAGE).items():
            day = _day(key, USAGE)
            if day is None or day < since:
                continue
            try:
                rows.append((UsageRow.model_validate_json(value), key))
            except ValueError:
                print(f"usage entry {key} is broken, skipped")
        return rows

    def save(row, _key=None):
        key = usage_key(row)
        memory.put(key, row.model_dump_json())
        return key

    return load, save


# --- her two pages ------------------------------------------------------------------
def check_page(name, text):
    """The page name and its text, or ValueError: a known page, never too long."""
    if name not in PAGES:
        raise ValueError(f"pagina sconosciuta: {name}")
    text = (text or "").strip()
    if len(text) > MAX_PAGE:
        raise ValueError(f"il testo è troppo lungo (al massimo {MAX_PAGE} caratteri)")
    return text


def read_page(memory, name):
    """The page text; '' when it was never written. A Supabase failure raises, so
    LifeContext keeps the last good text and shows the error."""
    check_page(name, "")
    return memory.get(PAGE + name) or ""


def write_page(memory, name, text):
    text = check_page(name, text)
    memory.put(PAGE + name, text)
    return text


# --- the first copy from Notion -----------------------------------------------------
def import_once(memory, name, read_notion):
    """Copy what Notion holds into Supabase, once. ``read_notion() -> {kv key: text}``.

    Keys already in Supabase are never overwritten (what she saved there wins).
    Returns how many entries were copied, or None when it was already done or
    the Notion read failed (then it is tried again at the next start)."""
    marker = IMPORTED + name
    if memory.get(marker):
        return None
    try:
        entries = read_notion()
    except Exception as failure:  # Notion down or the page not shared: try at the next start
        print(f"{name}: not copied from Notion yet: {type(failure).__name__}: {failure}")
        return None
    copied = 0
    for key, value in entries.items():
        if value and memory.get(key) is None:
            memory.put(key, value)
            copied += 1
    memory.put(marker, date.today().isoformat())
    return copied


def notion_mood_entries(rows):
    """query_mood's {day: (Mood, page_id)} as kv entries."""
    return {mood_key(day): mood.model_dump_json() for day, (mood, _page) in rows.items()}


def notion_focus_entries(rows):
    return {focus_key(monday): text for monday, (text, _page) in rows.items()}


def notion_usage_entries(rows):
    return {usage_key(row): row.model_dump_json() for row, _page in rows}


def notion_page_entries(name, text):
    check_page(name, "")
    return {PAGE + name: (text or "").strip()[:MAX_PAGE]}

