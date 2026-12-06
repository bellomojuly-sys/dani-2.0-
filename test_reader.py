"""The read tools of D2-056 with fake sources: accepted case and each refusal."""

from datetime import date, datetime

import pytest

from models import AMSTERDAM, Event, Project, Task
from reader import MAX_DAYS, build_read_tools, parse_pages

TASKS = [
    Task(id="1", title="AMX-16 preview", area="University", status="Not Started", deadline=date(2026, 11, 28)),
    Task(id="2", title="D2-056 read tools", area="University", status="In Progress"),
    Task(id="3", title="CV in inglese", area="Carriera / ICT", status="Not Started", deadline=date(2026, 12, 20)),
]
EVENTS = [
    Event(calendar="lavoro", title="Turno", start=datetime(2026, 12, 4, 17, 0, tzinfo=AMSTERDAM),
          end=datetime(2026, 12, 4, 23, 0, tzinfo=AMSTERDAM)),
    Event(calendar="Fontys", title="Deadline Betsy", start=datetime(2026, 12, 5, 0, 0, tzinfo=AMSTERDAM),
          end=datetime(2026, 12, 6, 0, 0, tzinfo=AMSTERDAM), all_day=True),
]
PROJECTS = [Project(id="p", name="Lavoro part-time in AI", type="1-Year Goal", area="Carriera / ICT",
                    status="Active", due=date(2026, 12, 31), target="un contratto firmato")]
PAGES = {"piano di vita": "page-1", "Betsy roadmap": "page-2"}


@pytest.fixture
def tools():
    seen = {"events": [], "pages": []}

    def fetch_events(start, end):
        seen["events"].append((start, end))
        return EVENTS

    def fetch_text(page_id):
        seen["pages"].append(page_id)
        return "## Obiettivi\n- lavoro entro dicembre"

    built = build_read_tools(fetch_events, lambda: TASKS, lambda: PROJECTS, PAGES, fetch_text)
    run = {name: function for name, (_, function) in built.items()}
    run["seen"] = seen
    run["schemas"] = {name: schema for name, (schema, _) in built.items()}
    return run


def test_read_calendar_reads_any_period_with_the_end_day_included(tools):
    rows = tools["read_calendar"]({"start": "2026-12-01", "end": "2026-12-31"})
    assert tools["seen"]["events"] == [(date(2026, 12, 1), date(2027, 1, 1))]
    assert rows[0] == {"date": "2026-12-04", "time": "17:00-23:00", "calendar": "lavoro", "title": "Turno"}
    assert rows[1]["time"] == "all day"


@pytest.mark.parametrize("arguments, message", [
    ({"start": "2026-12-01"}, "YYYY-MM-DD"),
    ({"start": "1 dicembre", "end": "2026-12-31"}, "YYYY-MM-DD"),
    ({"start": "2026-12-31", "end": "2026-12-01"}, "before start"),
    ({"start": "2026-01-01", "end": "2026-12-31"}, f"at most {MAX_DAYS} days"),
    ({"start": "2026-12-01", "end": "2027-03-03"}, f"at most {MAX_DAYS} days"),  # 93 days
    ({"start": "2026-12-01", "end": "2026-12-02", "calendar": "x"}, "unknown arguments: calendar"),
])
def test_read_calendar_refusals_read_nothing(tools, arguments, message):
    assert message in tools["read_calendar"](arguments)["error"]
    assert tools["seen"]["events"] == []


def test_read_calendar_accepts_exactly_max_days(tools):
    assert isinstance(tools["read_calendar"]({"start": "2026-12-01", "end": "2027-03-02"}), list)  # 92 days


def test_read_tasks_without_filters_gives_every_open_task(tools):
    rows = tools["read_tasks"]({})
    assert [row["title"] for row in rows] == ["AMX-16 preview", "D2-056 read tools", "CV in inglese"]
    assert rows[0] == {"title": "AMX-16 preview", "area": "University", "status": "Not Started",
                       "deadline": "2026-11-28", "minutes": None, "priority": None}


def test_read_tasks_filters_combine(tools):
    assert [r["title"] for r in tools["read_tasks"]({"area": "university"})] == ["AMX-16 preview", "D2-056 read tools"]
    assert [r["title"] for r in tools["read_tasks"]({"contains": "amx"})] == ["AMX-16 preview"]
    assert [r["title"] for r in tools["read_tasks"]({"due_before": "2026-12-01"})] == ["AMX-16 preview"]
    assert tools["read_tasks"]({"area": "University", "contains": "CV"}) == []


@pytest.mark.parametrize("arguments, message", [
    ({"area": 3}, "area must be text"),
    ({"contains": ["x"]}, "contains must be text"),
    ({"due_before": "presto"}, "due_before must be a date"),
    ({"project": "Betsy"}, "unknown arguments: project"),
])
def test_read_tasks_refusals(tools, arguments, message):
    assert message in tools["read_tasks"](arguments)["error"]


def test_read_projects_gives_goals_without_the_notion_id(tools):
    assert tools["read_projects"]({}) == [{
        "name": "Lavoro part-time in AI", "type": "1-Year Goal", "area": "Carriera / ICT", "status": "Active",
        "due": "2026-12-31", "target": "un contratto firmato", "notes": ""}]
    assert "unknown arguments" in tools["read_projects"]({"all": True})["error"]


def test_read_page_reads_only_allowed_pages(tools):
    answer = tools["read_page"]({"name": "Piano di Vita"})
    assert answer == {"name": "Piano di Vita", "text": "## Obiettivi\n- lavoro entro dicembre"}
    assert tools["seen"]["pages"] == ["page-1"]
    refused = tools["read_page"]({"name": "Diario segreto"})
    assert "unknown page" in refused["error"] and "Betsy roadmap" in refused["error"]
    assert "unknown page" in tools["read_page"]({})["error"]
    assert tools["seen"]["pages"] == ["page-1"]  # a refusal reads nothing
    assert tools["schemas"]["read_page"]["function"]["parameters"]["properties"]["name"]["enum"] == sorted(PAGES)


def test_tools_without_a_source_are_not_offered():
    built = build_read_tools(lambda s, e: [], lambda: [])
    assert set(built) == {"read_calendar", "read_tasks"}
    assert set(build_read_tools(lambda s, e: [], lambda: [], pages=PAGES)) == {"read_calendar", "read_tasks"}


def test_parse_pages_reads_env_and_refuses_typos():
    assert parse_pages(" piano di vita = abc ; Betsy=def; ") == {"piano di vita": "abc", "Betsy": "def"}
    assert parse_pages(None) == {}
    for bad in ("piano di vita", "=abc", "nome="):
        with pytest.raises(ValueError, match="name=page_id"):
            parse_pages(bad)


def test_due_before_includes_the_day_itself(tools):
    # Mutation testing (25 Nov) found that "<=" could become "<" unnoticed.
    assert [r["title"] for r in tools["read_tasks"]({"due_before": "2026-11-28"})] == ["AMX-16 preview"]


# --- D2-085: search her whole Notion, read what was found ------------------------------


def _notion_tools():
    from reader import build_read_tools

    searched = []

    def search(query):
        searched.append(query)
        return [{"id": "p1", "kind": "page", "title": "Betsy roadmap", "edited": "2026-11-30"},
                {"id": "d1", "kind": "database", "title": "Portfolio MA-AAI", "edited": "2026-11-29"}]

    tools = build_read_tools(lambda s, e: [], lambda: [], pages={"piano di vita": "life"},
                             fetch_text=lambda page_id: f"text of {page_id}",
                             search=search, fetch_rows=lambda database_id: [f"row of {database_id}"])
    return tools, searched


def test_search_then_read_a_found_page_or_database():
    tools, searched = _notion_tools()
    search, read = tools["search_notion"][1], tools["read_page"][1]
    assert read({"id": "p1"}) == {"error": "give a page name from the list or an id that search_notion returned"}
    assert [row["id"] for row in search({"query": " betsy "})] == ["p1", "d1"] and searched == ["betsy"]
    assert read({"id": "p1"}) == {"id": "p1", "text": "text of p1"}
    assert read({"id": "d1"}) == {"id": "d1", "rows": ["row of d1"]}
    assert read({"name": "Piano di vita"}) == {"name": "Piano di vita", "text": "text of life"}


def test_a_guessed_id_or_bad_arguments_are_refused():
    tools, _ = _notion_tools()
    search, read = tools["search_notion"][1], tools["read_page"][1]
    assert "error" in read({"id": "invented"}) and "error" in read({"page": "x"})
    assert "error" in search({"query": 3}) and "error" in search({"q": "x"})


def test_without_search_the_old_allow_list_tool_stays():
    from reader import build_read_tools

    tools = build_read_tools(lambda s, e: [], lambda: [], pages={"piano di vita": "life"}, fetch_text=lambda i: "t")
    assert "search_notion" not in tools and "piano di vita" in str(tools["read_page"][0])


# --- D2-130: edges mutation testing showed were never checked ------------------------------

def test_one_day_is_a_valid_window_and_unknown_arguments_are_refused_by_every_notion_tool():
    asked = []
    tools = build_read_tools(lambda start, end: asked.append((start, end)) or [], lambda: [],
                             search=lambda query: [], fetch_text=lambda page_id: "", fetch_rows=lambda db: [])
    assert tools["read_calendar"][1]({"start": "2026-12-08", "end": "2026-12-08"}) == []
    assert asked == [(date(2026, 12, 8), date(2026, 12, 9))]
    assert tools["search_notion"][1]({"query": "x", "page": 2}) == {"error": "unknown arguments: page"}
    assert tools["read_page"][1]({"id": "x", "extra": 1}) == {"error": "unknown arguments: extra"}
    assert "Names you can use directly" not in tools["read_page"][0]["function"]["description"]


@pytest.mark.parametrize("missing", ["search", "fetch_text", "fetch_rows"])
def test_searching_notion_needs_all_three_sources(missing):
    sources = {"search": lambda query: [], "fetch_text": lambda page_id: "", "fetch_rows": lambda db: []}
    sources[missing] = None
    assert "search_notion" not in build_read_tools(lambda s, e: [], lambda: [], **sources)


def test_an_empty_piece_is_skipped_and_an_id_may_hold_an_equals_sign():
    assert parse_pages("; Piano=p1;;Area=a=b") == {"Piano": "p1", "Area": "a=b"}
