"""Read Giulia's open tasks from her Notion Tasks database.

Plain HTTPS + JSON with the standard library (urllib), no Notion SDK: one
visible request we can read and explain (Decision Log 2026-11-05). The token
comes from the environment and travels only in the Authorization header; it is
never part of a URL or of an error message.

Two writes exist, both behind an action of Giulia's:
  - ``mark_done``   sets Status = Done on a single page, after she ticks it
                    (Decision Log 2026-11-10);
  - ``create_task`` creates one task page, after she confirms a proposal from
                    the chat (D2-055).

Two layers, so each can be tested on its own:
  - ``task_from_page``    turns one Notion page (a dict) into a typed Task;
  - ``query_open_tasks``  calls the API (through an injectable ``http``
                          function) and maps every page it returns.
"""

import json
from urllib import error, request

from pydantic import ValidationError

from models import Project, Task

API = "https://api.notion.com/v1"
# Pinned on purpose: a new Notion API version cannot silently change the shape
# of the pages we read.
VERSION = "2022-06-28"

# Everything that is not Done is open. A "Done" filter in the query means we
# never download finished tasks only to drop them here.
OPEN_FILTER = {"property": "Status", "select": {"does_not_equal": "Done"}}


def send_json(method, url, headers, body, opener=request.urlopen, timeout=20):
    """Send a JSON body with ``method`` and return the decoded JSON answer.

    A failed request raises RuntimeError with the status code and the start of
    the body. The headers (where the token lives) are never in the message.
    ``opener`` is injectable so tests never touch the network.
    """
    data = None if body is None else json.dumps(body).encode()
    req = request.Request(url, data=data, headers=headers, method=method)
    try:
        with opener(req, timeout=timeout) as response:
            return json.loads(response.read())
    except error.HTTPError as failure:
        detail = failure.read().decode(errors="replace")[:300]
        raise RuntimeError(f"Notion answered HTTP {failure.code}: {detail}") from None
    except error.URLError as failure:
        raise RuntimeError(f"Notion could not be reached: {failure.reason}") from None


def post_json(url, headers, body, opener=request.urlopen, timeout=20):
    """POST: used to query the database (a read)."""
    return send_json("POST", url, headers, body, opener, timeout)


def get_json(url, headers, body=None, opener=request.urlopen, timeout=20):
    """GET: used to read the blocks of a page (a read, no body)."""
    return send_json("GET", url, headers, None, opener, timeout)


def patch_json(url, headers, body, opener=request.urlopen, timeout=20):
    """PATCH: used to change one page (a write)."""
    return send_json("PATCH", url, headers, body, opener, timeout)


def _headers(token):
    return {
        "Authorization": f"Bearer {token}",
        "Notion-Version": VERSION,
        "Content-Type": "application/json",
    }


def _plain_text(rich_text):
    """Join the plain_text parts of a Notion rich-text / title array."""
    return "".join(part.get("plain_text", "") for part in rich_text or [])


def _select_name(prop):
    """The chosen option name of a select property, or None when empty."""
    return (prop.get("select") or {}).get("name")


def task_from_page(page):
    """Map one Notion page of the Tasks database to a typed Task.

    Property names are the real ones of Giulia's database ("Task Name",
    "Area", "Status", "Due Date", "Estimated Time", "Priority", "Next Action",
    "Ordine").
    A page with a missing or wrong field raises ValueError naming the page, so
    a bad row is never silently turned into a task.
    """
    props = page.get("properties", {})
    due = (props.get("Due Date") or {}).get("date") or {}
    earliest = (props.get("Earliest Start") or {}).get("date") or {}
    try:
        return Task(
            id=page["id"],
            title=_plain_text(props["Task Name"]["title"]),
            area=_select_name(props.get("Area") or {}),
            status=_select_name(props.get("Status") or {}),
            deadline=(due.get("start") or None) and due["start"][:10],
            duration_minutes=(props.get("Estimated Time") or {}).get("number"),
            priority=_select_name(props.get("Priority") or {}),
            next_action=bool((props.get("Next Action") or {}).get("checkbox", False)),
            order=(props.get("Ordine") or {}).get("number"),
            earliest_start=(earliest.get("start") or None) and earliest["start"][:10],
            energy=_select_name(props.get("Energy Level") or {}),
        )
    except (KeyError, ValidationError) as problem:
        raise ValueError(f"Notion page {page.get('id')!r} is not a valid task: {problem}")


def query_open_tasks(token, database_id, http=post_json):
    """Return every open task of the database as typed Task objects.

    Notion answers 100 pages at a time; while ``has_more`` is true we ask for
    the next page with ``start_cursor``. Every page is validated by
    task_from_page, so one bad row stops the run with a clear error instead
    of producing a half-wrong task list.
    """
    tasks = []
    cursor = None
    while True:
        body = {"filter": OPEN_FILTER, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
        tasks.extend(task_from_page(page) for page in answer.get("results", []))
        if not answer.get("has_more"):
            return tasks
        cursor = answer["next_cursor"]


def query_tasks_due(token, database_id, day, http=post_json):
    """D2-152: every task whose Due Date is ``day``, whatever its status, so the
    widget can show the ones already done as ticked. Paged and validated like
    ``query_open_tasks``: one bad row is an error, never a shorter list."""
    tasks = []
    cursor = None
    while True:
        body = {"filter": {"property": "Due Date", "date": {"equals": day.isoformat()}}, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
        tasks.extend(task_from_page(page) for page in answer.get("results", []))
        if not answer.get("has_more"):
            return tasks
        cursor = answer["next_cursor"]


def _same_id(a, b):
    return (a or "").replace("-", "").lower() == (b or "").replace("-", "").lower()


def task_status(token, database_id, page_id, http=get_json):
    """D2-152: the Status of one task page, read before ``complete_task`` writes.

    The page must belong to her Tasks database: any other Notion page is refused
    with ValueError, so the MCP tool can never change a page outside it."""
    page = http(f"{API}/pages/{page_id}", _headers(token))
    parent = page.get("parent") or {}
    if not _same_id(parent.get("database_id"), database_id):
        raise ValueError(f"page {page_id!r} is not a task of the Tasks database")
    return _select_name((page.get("properties") or {}).get("Status") or {})


def query_recent_done(token, database_id, since, http=post_json):
    """D2-084: the tasks marked Done since ``since`` (a date), newest first.

    Notion has no "done on" date, so the page's last edit stands for it: a task
    edited after it was closed shows the later date. Returns plain dicts
    {"title", "area", "done"} for the prompt; a bad row is skipped, not fatal,
    because this list is context, not something Dani acts on.
    """
    body = {"filter": {"and": [
        {"property": "Status", "select": {"equals": "Done"}},
        {"timestamp": "last_edited_time", "last_edited_time": {"on_or_after": since.isoformat()}},
    ]}, "sorts": [{"timestamp": "last_edited_time", "direction": "descending"}], "page_size": 100}
    answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
    done = []
    for page in answer.get("results", []):
        props = page.get("properties", {})
        title = _plain_text((props.get("Task Name") or {}).get("title") or [])
        if title:
            done.append({"title": title, "area": _select_name(props.get("Area") or {}),
                         "done": (page.get("last_edited_time") or "")[:10]})
    return done


def query_done_times(token, database_id, http=post_json):
    """D2-122: her Done tasks that have both an estimate and a real time, as
    {"title", "estimated", "actual"} in minutes. Context for the estimates: a
    bad row is skipped, never fatal."""
    body = {"filter": {"and": [
        {"property": "Status", "select": {"equals": "Done"}},
        {"property": "Estimated Time", "number": {"is_not_empty": True}},
        {"property": "Actual Time", "number": {"is_not_empty": True}},
    ]}, "page_size": 100}
    answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
    samples = []
    for page in answer.get("results", []):
        props = page.get("properties", {})
        title = _plain_text((props.get("Task Name") or {}).get("title") or [])
        estimated = (props.get("Estimated Time") or {}).get("number")
        actual = (props.get("Actual Time") or {}).get("number")
        if title and estimated and actual:
            samples.append({"title": title, "estimated": estimated, "actual": actual})
    return samples


def create_task(token, database_id, title, area=None, deadline=None, duration_minutes=None, http=post_json):
    """Create one task page in the Tasks database and return it as a typed Task.

    Only the fields that were given are sent, plus Status = "Not Started" and
    Type = "Task" so the new page is a normal open task. The answer is Notion's
    own copy of the page: mapping it through ``task_from_page`` is the
    read-back — a page Notion reports differently from what was asked raises
    instead of reporting a success that did not happen.
    """
    title = (title or "").strip()
    if not title:
        raise ValueError("a task needs a title")
    properties = {
        "Task Name": {"title": [{"text": {"content": title}}]},
        "Status": {"select": {"name": "Not Started"}},
        "Type": {"select": {"name": "Task"}},
    }
    if area:
        properties["Area"] = {"select": {"name": area}}
    if deadline:
        properties["Due Date"] = {"date": {"start": deadline.isoformat()}}
    if duration_minutes:
        properties["Estimated Time"] = {"number": duration_minutes}
    body = {"parent": {"database_id": database_id}, "properties": properties}
    answer = http(f"{API}/pages", _headers(token), body)
    made = task_from_page(answer)
    if made.title != title:
        raise RuntimeError(f"Notion did not confirm the new task (it says {made.title!r})")
    return made


STATUSES = ("Not Started", "In Progress", "Waiting", "Done")


def set_status(token, page_id, status, http=patch_json):
    """Set Status on one task page, and check Notion really did it.

    The only field sent is Status, so nothing else on the page can change.
    Notion answers with the updated page: if its Status is not the one asked we
    raise instead of reporting a success that did not happen (read-back).
    D2-079 uses it to put a task back the way it was ("Annulla").
    """
    if status not in STATUSES:
        raise ValueError(f"unknown status {status!r}")
    body = {"properties": {"Status": {"select": {"name": status}}}}
    answer = http(f"{API}/pages/{page_id}", _headers(token), body)
    found = _select_name((answer.get("properties") or {}).get("Status") or {})
    if found != status:
        raise RuntimeError(f"Notion did not confirm Status = {status} (it says {found!r})")
    return True


def set_actual_time(token, page_id, minutes, http=patch_json):
    """D2-121: write how long a task really took in "Actual Time" (minutes).

    Only that property is sent; Notion's answer must show the same number
    (read-back), or we raise instead of reporting a save that did not happen.
    """
    if not isinstance(minutes, int) or minutes <= 0:
        raise ValueError(f"not a duration in minutes: {minutes!r}")
    body = {"properties": {"Actual Time": {"number": minutes}}}
    answer = http(f"{API}/pages/{page_id}", _headers(token), body)
    found = ((answer.get("properties") or {}).get("Actual Time") or {}).get("number")
    if found != minutes:
        raise RuntimeError(f"Notion did not confirm Actual Time = {minutes} (it says {found!r})")
    return True


def mark_done(token, page_id, http=patch_json):
    """Set Status = Done on one task page, with read-back (see set_status)."""
    return set_status(token, page_id, "Done", http)


# --- D2-056: the rest of the picture (projects and goals, life-plan pages) ----

# Projects and goals that are still alive; Done and Missed ones are history.
LIVE_PROJECTS_FILTER = {"and": [
    {"property": "Status", "select": {"does_not_equal": "Done"}},
    {"property": "Status", "select": {"does_not_equal": "Missed"}},
]}


def project_from_page(page):
    """Map one page of the Projects & Goals database to a typed Project.

    A page with a missing or wrong field raises ValueError naming the page.
    """
    props = page.get("properties", {})
    due = (props.get("Due Date") or {}).get("date") or {}
    try:
        return Project(
            id=page["id"],
            name=_plain_text(props["Name"]["title"]),
            type=_select_name(props.get("Type") or {}),
            area=_select_name(props.get("Area") or {}),
            status=_select_name(props.get("Status") or {}),
            due=(due.get("start") or None) and due["start"][:10],
            target=_plain_text((props.get("Target Metric") or {}).get("rich_text")),
            notes=_plain_text((props.get("Notes") or {}).get("rich_text")),
        )
    except (KeyError, ValidationError) as problem:
        raise ValueError(f"Notion page {page.get('id')!r} is not a valid project: {problem}")


def query_projects(token, database_id, http=post_json):
    """Return every live project and goal as typed Project objects (all pages)."""
    projects, cursor = [], None
    while True:
        body = {"filter": LIVE_PROJECTS_FILTER, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
        projects.extend(project_from_page(page) for page in answer.get("results", []))
        if not answer.get("has_more"):
            return projects
        cursor = answer["next_cursor"]


MAX_PAGE_CHARS = 16000  # a long page is cut, so one read cannot flood the prompt


def block_text(block):
    """The plain text of one block, with a marker for headings and list items.

    Blocks without text (images, dividers, databases) give an empty string.
    """
    kind = block.get("type", "")
    text = _plain_text((block.get(kind) or {}).get("rich_text"))
    if not text:
        return ""
    if kind.startswith("heading_"):
        return "#" * int(kind[-1]) + " " + text
    if kind in ("bulleted_list_item", "numbered_list_item", "to_do"):
        return "- " + text
    return text


# Blocks whose children belong to the same page (a toggle's content, list
# sub-items, columns). A sub-page or a database inside is never opened.
NESTED = {"toggle", "callout", "quote", "column_list", "column", "synced_block",
          "bulleted_list_item", "numbered_list_item", "to_do", "heading_1", "heading_2", "heading_3"}
MAX_DEPTH = 3


def page_text(token, page_id, http=get_json, limit=MAX_PAGE_CHARS):
    """Return the text of a page, at most ``limit`` characters.

    Read-only: only GET requests. Content inside toggles, callouts, columns
    and nested lists is read too (D2-058: the life plan is written in
    toggles), down to MAX_DEPTH levels and indented by level; sub-pages and
    databases are never opened, so one call is one page.
    """
    lines = []

    def full():
        return len("\n".join(lines)) > limit

    def read(block_id, depth):
        cursor = None
        while True:
            url = f"{API}/blocks/{block_id}/children?page_size=100"
            if cursor:
                url += f"&start_cursor={cursor}"
            answer = http(url, _headers(token))
            for block in answer.get("results", []):
                line = block_text(block)
                if line:
                    lines.append("  " * depth + line)
                if full():
                    return
                if block.get("has_children") and block.get("type") in NESTED and depth + 1 < MAX_DEPTH:
                    read(block["id"], depth + 1)
                    if full():
                        return
            if not answer.get("has_more"):
                return
            cursor = answer["next_cursor"]

    read(page_id, 0)
    text = "\n".join(lines)
    if len(text) > limit:
        return text[:limit] + "\n[... page cut here]"
    return text


def task_steps(token, page_id, http=get_json):
    """D2-123: the sub-phases of a task page, its top-level to-dos in order
    ({"text", "done"}), and its "Obiettivo:" line (or None). One GET of the
    page's first 100 blocks; read-only."""
    answer = http(f"{API}/blocks/{page_id}/children?page_size=100", _headers(token))
    steps, goal = [], None
    for block in answer.get("results", []):
        kind = block.get("type")
        text = _plain_text((block.get(kind) or {}).get("rich_text"))
        if kind == "to_do" and text.strip():
            steps.append({"text": text.strip(), "done": bool(block["to_do"].get("checked"))})
        elif goal is None and text.casefold().startswith("obiettivo"):
            goal = text.split(":", 1)[-1].strip() or None
    return {"steps": steps, "goal": goal}


# --- D2-057: token usage, one row per day, model and kind -----------------------


def _usage_properties(row):
    return {
        "Name": {"title": [{"text": {"content": f"{row.day.isoformat()} {row.kind} {row.model}"}}]},
        "Day": {"date": {"start": row.day.isoformat()}},
        "Model": {"rich_text": [{"text": {"content": row.model}}]},
        "Kind": {"rich_text": [{"text": {"content": row.kind}}]},
        "Input tokens": {"number": row.input_tokens},
        "Output tokens": {"number": row.output_tokens},
        "Calls": {"number": row.calls},
    }


def usage_from_page(page):
    """Map one page of the usage database to (UsageRow, page_id)."""
    from usage import UsageRow  # usage.py does not import Notion; the link goes one way

    props = page.get("properties", {})
    try:
        row = UsageRow(
            day=props["Day"]["date"]["start"][:10],
            model=_plain_text(props["Model"]["rich_text"]),
            kind=_plain_text(props["Kind"]["rich_text"]),
            input_tokens=props["Input tokens"]["number"] or 0,
            output_tokens=props["Output tokens"]["number"] or 0,
            calls=props["Calls"]["number"] or 0,
        )
    except (KeyError, TypeError, ValidationError) as problem:
        raise ValueError(f"Notion page {page.get('id')!r} is not a valid usage row: {problem}")
    return row, page["id"]


def query_usage(token, database_id, since, http=post_json):
    """Every usage row from ``since`` (a date) on, as [(UsageRow, page_id)]."""
    rows, cursor = [], None
    while True:
        body = {"filter": {"property": "Day", "date": {"on_or_after": since.isoformat()}}, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
        rows.extend(usage_from_page(page) for page in answer.get("results", []))
        if not answer.get("has_more"):
            return rows
        cursor = answer["next_cursor"]


def save_usage(token, database_id, row, page_id=None, create=post_json, update=patch_json):
    """Create the row (page_id None) or overwrite its totals; return the page id.

    Only the usage database is touched: a new page always has it as parent.
    """
    properties = _usage_properties(row)
    if page_id is None:
        page = create(f"{API}/pages", _headers(token),
                      {"parent": {"database_id": database_id}, "properties": properties})
    else:
        page = update(f"{API}/pages/{page_id}", _headers(token), {"properties": properties})
    return page["id"]


# --- D2-060: the week's focus, one row per week (its Monday) ---------------------


def query_focus(token, database_id, since, http=post_json):
    """{monday: (focus text, page_id)} for every week from ``since`` on."""
    from datetime import date

    weeks, cursor = {}, None
    while True:
        body = {"filter": {"property": "Week", "date": {"on_or_after": since.isoformat()}}, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
        for page in answer.get("results", []):
            props = page.get("properties", {})
            start = ((props.get("Week") or {}).get("date") or {}).get("start")
            if not start:
                continue  # a row without a week is ignored, never guessed
            weeks[date.fromisoformat(start[:10])] = (_plain_text((props.get("Focus") or {}).get("rich_text")), page["id"])
        if not answer.get("has_more"):
            return weeks
        cursor = answer["next_cursor"]


def save_focus(token, database_id, monday, text, page_id=None, create=post_json, update=patch_json):
    """Create the week's row or overwrite its focus; return the page id."""
    properties = {
        "Name": {"title": [{"text": {"content": f"Settimana del {monday.isoformat()}"}}]},
        "Week": {"date": {"start": monday.isoformat()}},
        "Focus": {"rich_text": [{"text": {"content": text}}]},
    }
    if page_id is None:
        page = create(f"{API}/pages", _headers(token), {"parent": {"database_id": database_id}, "properties": properties})
    else:
        page = update(f"{API}/pages/{page_id}", _headers(token), {"properties": properties})
    return page["id"]


# --- D2-064: the mood diary, one row per day ---------------------------------------


def query_mood(token, database_id, since, http=post_json):
    """{day: (Mood, page_id)} for every day from ``since`` on; bad rows are skipped."""
    from datetime import date

    from mood import Mood

    days, cursor = {}, None
    while True:
        body = {"filter": {"property": "Day", "date": {"on_or_after": since.isoformat()}}, "page_size": 100}
        if cursor:
            body["start_cursor"] = cursor
        answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
        for page in answer.get("results", []):
            props = page.get("properties", {})
            start = ((props.get("Day") or {}).get("date") or {}).get("start")
            try:
                mood = Mood(energy=(props.get("Energy") or {}).get("number"),
                            sleep=(props.get("Sleep") or {}).get("number"),
                            note=_plain_text((props.get("Note") or {}).get("rich_text")))
            except ValidationError:
                continue  # a row she edited by hand into an invalid value is ignored, never guessed
            if start:
                days[date.fromisoformat(start[:10])] = (mood, page["id"])
        if not answer.get("has_more"):
            return days
        cursor = answer["next_cursor"]


def save_mood(token, database_id, day, mood, page_id=None, create=post_json, update=patch_json):
    """Create the day's row or overwrite it; return the page id."""
    properties = {
        "Name": {"title": [{"text": {"content": f"{day.isoformat()} · energia {mood.energy}/5"}}]},
        "Day": {"date": {"start": day.isoformat()}},
        "Energy": {"number": mood.energy},
        "Sleep": {"number": mood.sleep},
        "Note": {"rich_text": [{"text": {"content": mood.note}}] if mood.note else []},
    }
    if page_id is None:
        page = create(f"{API}/pages", _headers(token), {"parent": {"database_id": database_id}, "properties": properties})
    else:
        page = update(f"{API}/pages/{page_id}", _headers(token), {"properties": properties})
    return page["id"]


# --- D2-085: her whole Notion, read-only ------------------------------------------

MAX_SEARCH = 20
MAX_ROWS = 60


def _object_title(obj):
    """The title of a page (its title property) or of a database (its title)."""
    if obj.get("object") == "database":
        return _plain_text(obj.get("title") or [])
    for prop in (obj.get("properties") or {}).values():
        if prop.get("type") == "title":
            return _plain_text(prop.get("title") or [])
    return ""


def search(token, query, http=post_json):
    """Pages and databases shared with the integration whose title matches ``query``.

    Returns [{"id", "kind" ("page" or "database"), "title", "edited"}], at most
    MAX_SEARCH. What Dani can find is exactly what Giulia shared with the
    integration in Notion: that sharing is the boundary.
    """
    body = {"query": query, "page_size": MAX_SEARCH,
            "sort": {"direction": "descending", "timestamp": "last_edited_time"}}
    answer = http(f"{API}/search", _headers(token), body)
    found = []
    for obj in answer.get("results", []):
        if obj.get("object") not in ("page", "database") or obj.get("archived") or obj.get("in_trash"):
            continue
        found.append({"id": obj["id"], "kind": obj["object"], "title": _object_title(obj) or "(senza titolo)",
                      "edited": (obj.get("last_edited_time") or "")[:10]})
    return found


def _value(prop):
    """One property as short text (select, status, date, number, checkbox, text)."""
    kind = prop.get("type")
    if kind in ("select", "status"):
        return (prop.get(kind) or {}).get("name") or ""
    if kind == "multi_select":
        return ", ".join(option.get("name", "") for option in prop.get("multi_select") or [])
    if kind == "date":
        return ((prop.get("date") or {}).get("start") or "")[:10]
    if kind == "number":
        return "" if prop.get("number") is None else f"{prop['number']:g}"
    if kind == "checkbox":
        return "sì" if prop.get("checkbox") else ""
    if kind in ("rich_text", "title"):
        return _plain_text(prop.get(kind) or [])
    return ""


def database_rows(token, database_id, http=post_json, limit=MAX_ROWS):
    """The rows of a database as short lines "Title — Prop: value; ...", newest edit first."""
    body = {"page_size": min(limit, 100), "sorts": [{"timestamp": "last_edited_time", "direction": "descending"}]}
    answer = http(f"{API}/databases/{database_id}/query", _headers(token), body)
    lines = []
    for page in answer.get("results", [])[:limit]:
        props = page.get("properties") or {}
        title = _object_title(page) or "(senza titolo)"
        details = [f"{name}: {_value(prop)}" for name, prop in props.items()
                   if prop.get("type") != "title" and _value(prop)]
        lines.append(title + (" — " + "; ".join(details) if details else ""))
    return lines



# --- D2-120: "parcheggia: X" ------------------------------------------------------

# Her "Parcheggio idee" database (Home): ideas parked until the active work is
# in order. Not a secret; NOTION_PARKING_DB_ID overrides it.
PARKING_DATABASE_ID = "b71b60c5-0204-4202-85bc-017a340675e2"


def park_idea(token, database_id, idea, http=post_json):
    """Create one page in Parcheggio idee: Idea = ``idea``, Stato = Parcheggiata.

    Read-back: Notion's answer must carry the page id and the same title,
    otherwise RuntimeError. Returns the page id."""
    idea = " ".join((idea or "").split())
    if not idea:
        raise ValueError("an idea needs a text")
    body = {"parent": {"database_id": database_id},
            "properties": {"Idea": {"title": [{"text": {"content": idea}}]},
                           "Stato": {"status": {"name": "Parcheggiata"}}}}
    answer = http(f"{API}/pages", _headers(token), body)
    said = _plain_text(((answer.get("properties") or {}).get("Idea") or {}).get("title"))
    if not answer.get("id") or said != idea:
        raise RuntimeError(f"Notion did not confirm the parked idea (it says {said!r})")
    return answer["id"]
