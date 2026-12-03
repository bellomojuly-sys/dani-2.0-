"""The five evaluation questions of gate M07 (D2-032), in one command.

Each case is a question Giulia would really ask, with the facts the answer
must contain. The facts come from the saved fixtures (the same week the demo
uses, 10-16 November 2026), so a right answer is checkable by a human and by
this script. A fact is a list of acceptable spellings: the answer passes the
fact when it contains any of them, case-insensitively.

    python3 evals.py                 # asks the real model once per question
    python3 evals.py --plan          # D2-059: the planning cases, checked on the blocks
    python3 evals.py --replan        # D2-077: her real "ripianificameli" of 29 Nov, three runs
    python3 evals.py --done          # D2-079: does "ho finito X" mark the right tasks? three runs
    python3 evals.py --model M --base-url URL --key-env NAME   # measure another model

The command builds the prompt exactly like the dashboard chat (chat_reply on
Live.state), asks the model, checks the facts and prints PASS or FAIL per
case; the exit code is 0 only when all five pass. It needs DEEPSEEK_API_KEY
in ``.env`` and refuses clearly without it.

``run_evals`` takes the asking function as an argument, so the tests run the
whole harness with a fake model and never call the real API.
"""

from datetime import datetime, timedelta

from models import AMSTERDAM

# The clock the fixtures were written for: a Tuesday with a lesson.
NOW = datetime(2026, 11, 10, 13, 21, 5, tzinfo=AMSTERDAM)
CONTEXT = "Niente studio la domenica. Max 7 ore di studio al giorno."

CASES = [
    {
        "question": "Che impegni ho oggi in calendario?",
        "facts": [["Lezione MA-AAI"]],
    },
    {
        "question": "Quando è la call con Ruud?",
        "facts": [["12 novembre", "12/11", "mercoledì", "2026-11-12"], ["15:00", "15.00", "alle 15", "le 15"]],
    },
    {
        "question": "Qual è il mio task più urgente?",
        "facts": [["Notion client"]],
    },
    {
        "question": "Entro quando devo prenotare il dentista?",
        "facts": [["20 novembre", "20/11", "2026-11-20"]],
    },
    {
        "question": "Che giorno è la demo dello Sprint 3?",
        "facts": [["13 novembre", "13/11", "venerdì", "2026-11-13"]],
    },
]


def check_answer(answer, facts):
    """Return the facts the answer misses (empty list = the answer passes)."""
    found = answer.casefold()
    return [spellings for spellings in facts if not any(one.casefold() in found for one in spellings)]


def run_evals(ask, cases=CASES):
    """Ask every question and check its facts. ``ask(question) -> answer``.

    Returns one row per case: question, answer, passed, missing.
    """
    results = []
    for case in cases:
        answer = ask(case["question"])
        missing = check_answer(answer, case["facts"])
        results.append(
            {"question": case["question"], "answer": answer, "passed": not missing, "missing": missing}
        )
    return results


# --- D2-059: planning cases, checked by code on the proposed blocks --------------

PLAN_CASES = [
    {"question": "Pianificami domani: studio, progetti e un po' di tempo libero investito.",
     "invested": ["lettura", "leggere", "corso", "python", "sql", "palestra", "inglese", "c++"]},
    {"question": "Organizzami il resto della settimana partendo dai miei obiettivi.",
     "invested": ["lettura", "leggere", "corso", "python", "sql", "palestra", "inglese", "c++"]},
]


def plan_problems(turn, events, case):
    """What is wrong with the plan a turn proposed (empty list = it passes).

    The plan must exist, no block may break a rule (every warning of
    build_plan_proposals is a problem), and at least one block must be
    invested free time (a title with one of ``case["invested"]``).
    """
    from propose import build_plan_proposals

    if turn.get("plan") is None:
        return ["no plan was proposed"]
    try:
        numbers = iter(range(10**6))
        made = build_plan_proposals(turn["plan"], events, lambda: f"e{next(numbers)}")
    except ValueError as problem:
        return [f"the plan was refused: {problem}"]
    problems = [f"{p.title} {p.start:%a %d %H:%M}: {w}" for p in made for w in p.warnings]
    if not any(word in p.title.casefold() for p in made for word in case["invested"]):
        problems.append("no block of invested free time")
    return problems


def run_plan_evals(ask_turn, events, cases=PLAN_CASES):
    """``ask_turn(question) -> chat_turn result``; one row per case."""
    results = []
    for case in cases:
        turn = ask_turn(case["question"])
        problems = plan_problems(turn, events, case)
        results.append({"question": case["question"], "answer": turn.get("text", ""),
                        "passed": not problems, "missing": problems})
    return results


# --- D2-077: her real replanning question (29 Nov), checked by code --------------

REPLAN_FIXTURE = "fixtures/replan-2026-11-29.json"
# The reasoning must name the AMEXIO review of the 14th: the task is "Review del modulo con il team (demo)",
# so "review" and "demo" both name it.
REVIEW_WORDS = ["review", "demo"]
SLIP_WORDS = ["slitta", "slittano", "sposto", "spostiamo", "rimand", "non ci sta", "non entra", "dopo il", "rinvi"]


def load_replan(path=REPLAN_FIXTURE):
    """The fixture as (state for the prompt, events for the checks, context, question, now)."""
    import json

    from models import Event

    with open(path, encoding="utf-8") as handle:
        data = json.load(handle)
    state = {"now": data["now"], "days": data["days"], "events": data["events"], "blocks": [],
             "later_events": data["later_events"], "tasks": data["tasks"], "cycle": None}
    events = [Event(**row) for row in data["events"] + data["later_events"]]
    return state, events, data["context"], data["question"], datetime.fromisoformat(data["now"])


def replan_problems(turn, events, now):
    """What is wrong with the answer to "ripianificameli" (empty list = it passes).

    A plan must come back with a reasoning that names the review that drives the
    period (AMEXIO, the 14th) and says what slips; no block may break a rule of
    build_plan_proposals (Sunday, overlaps, 10:00, 16:00 on a shift day, 20:00,
    7 hours) or start before now.
    """
    from plan_message import plan_reasoning
    from propose import build_plan_proposals

    if turn.get("plan") is None:
        return ["no plan was proposed"]
    problems = []
    try:
        reasoning = plan_reasoning(turn["plan"], turn.get("text", "")).casefold()
    except ValueError as problem:
        return [str(problem)]
    if "amexio" not in reasoning or "14" not in reasoning or not any(word in reasoning for word in REVIEW_WORDS):
        problems.append("the reasoning does not name the AMEXIO review of the 14th")
    if not any(word in reasoning for word in SLIP_WORDS):
        problems.append("the reasoning does not say what slips")
    try:
        numbers = iter(range(10**6))
        made = build_plan_proposals(turn["plan"], events, lambda: f"b{next(numbers)}")
    except ValueError as problem:
        return problems + [f"the plan was refused: {problem}"]
    problems += [f"{p.title} {p.start:%a %d %H:%M}: {w}" for p in made for w in p.warnings]
    problems += [f"{p.title} {p.start:%a %d %H:%M}: starts in the past" for p in made if p.start < now]
    return problems


# --- D2-079: does Dani mark the right tasks? Her kind of sentences, checked by code ------

DONE_TASKS = [  # open tasks as in her Notion, anonymised for the public repository
    "Betsy · BT-011 Teoria: cos'è un agente (lettura + appunti)",
    "Betsy · BT-012 Teoria: tool calling e function schema",
    "Betsy · BT-013 Build: il primo agente legge il menu",
    "Betsy · G01 One agent",
    "AMEXIO · BE-07 Mappa l'output dell'analisi sull'input di ingest",
    "AMEXIO · BE-17b Integrare con la piattaforma del team",
    "AMEXIO · Integrare il database del team",
    "AMEXIO · Integrare la dashboard di monitoring",
    "Candidatura portale A (working student AI)",
    "Candidatura portale B (automation)",
    "Candidatura portale C (AI internship)",
]
# Each sentence with the tasks it covers, decided before running the model.
# An empty set means: mark nothing (too vague, or not about finishing work).
DONE_CASES = [
    {"question": "Ho chiuso tutta la teoria di G01.", "expected": {"BT-011", "BT-012"}},
    {"question": "Ho mandato le candidature A e B.", "expected": {"portale A", "portale B"}},
    {"question": "Finito BE-07, finalmente.", "expected": {"BE-07"}},
    {"question": "Fatto il primo agente, legge il menu e funziona!", "expected": {"BT-013"}},
    {"question": "Ho integrato il database del team, domani passo alla dashboard.", "expected": {"database del team"}},
    {"question": "Oggi ho finito con AMEXIO.", "expected": set()},
    {"question": "Oggi sono stanca morta.", "expected": set()},
]


def done_state(now="2026-12-01T20:00:00+01:00"):
    """A state with DONE_TASKS as her open tasks, in the order the model sees them (t1, t2, ...)."""
    tasks = [{"id": f"id{n}", "title": title, "area": "University", "deadline": None, "priority": None,
              "status": "Not Started", "duration_minutes": None} for n, title in enumerate(DONE_TASKS, 1)]
    return {"now": now, "days": [now[:10]], "events": [], "blocks": [], "tasks": tasks, "cycle": None}


def done_problems(turn, tasks, expected):
    """What is wrong with the tasks a turn marked (empty list = it passes).

    ``expected`` holds one marker per task that must be marked (a piece of its
    title); every other task must stay open. With an empty ``expected`` no
    mark_done may happen at all.
    """
    from done_tasks import build_done, task_refs

    if turn.get("done") is None:
        return [f"marked nothing, expected {sorted(expected)}"] if expected else []
    if not expected:
        return ["marked tasks, but this sentence should mark nothing (ask or just answer)"]
    try:
        marked = [task["title"] for task in build_done(turn["done"], task_refs(tasks))]
    except ValueError as problem:
        return [f"the call was refused: {problem}"]
    missing = [marker for marker in sorted(expected) if not any(marker in title for title in marked)]
    extra = [title for title in marked if not any(marker in title for marker in expected)]
    return [f"missing: {marker}" for marker in missing] + [f"wrong: {title}" for title in extra]


def run_done_evals(ask_turn, cases=DONE_CASES):
    """``ask_turn(question) -> chat_turn result``; one row per case."""
    tasks = done_state()["tasks"]
    results = []
    for case in cases:
        turn = ask_turn(case["question"])
        problems = done_problems(turn, tasks, case["expected"])
        results.append({"question": case["question"], "answer": turn.get("text", ""),
                        "passed": not problems, "missing": [[p] for p in problems]})
    return results


def fixture_state():
    """The dashboard state built from the saved fixtures at the fixed clock."""
    from dashboard import demo_sources
    from live import Live
    from store import UserSettings

    fetch_tasks, fetch_events = demo_sources()
    live = Live(
        fetch_tasks,
        fetch_events,
        lambda tasks, today, context: {"ok": False, "reason": "evals run without the priority model", "priority": None},
        clock=lambda: NOW,
    )
    live.refresh("all")
    return live.state(UserSettings(context=CONTEXT))


def main():  # pragma: no cover - the command calls the real model on purpose
    import os
    import sys

    from dotenv import load_dotenv
    from openai import OpenAI

    from chat import chat_reply

    def flag(name, default):
        return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default

    load_dotenv(".env")
    # The model is a key and an address: --model, --base-url and --key-env measure another one.
    key = os.environ.get(flag("--key-env", "DEEPSEEK_API_KEY"))
    if not key:
        print("The API key is missing in .env: the evaluations ask the real model.")
        sys.exit(2)
    client = OpenAI(api_key=key, base_url=flag("--base-url", "https://api.deepseek.com"))
    model = flag("--model", "deepseek-flash")
    state = fixture_state()
    if "--done" in sys.argv:
        from chat import chat_turn
        from done_tasks import MARK_DONE_SCHEMA
        from mood import RECORD_MOOD_SCHEMA

        state_done = done_state()
        results = []
        for number in range(1, int(flag("--runs", "3")) + 1):
            for row in run_done_evals(lambda q: chat_turn(client, "", state_done, [], q, model=model,
                                                          done_schema=MARK_DONE_SCHEMA,
                                                          mood_schema=RECORD_MOOD_SCHEMA)):
                results.append({**row, "question": f"run {number}: {row['question']}"})
    elif "--replan" in sys.argv:
        from chat import chat_turn
        from propose import PROPOSE_PLAN_SCHEMA

        replan_state, events, context, question, now = load_replan()
        runs = int(flag("--runs", "3"))
        results = []
        for number in range(1, runs + 1):
            turn = chat_turn(client, context, replan_state, [], question, model=model,
                             plan_schema=PROPOSE_PLAN_SCHEMA)
            problems = replan_problems(turn, events, now)
            shown = (turn.get("plan") or {}).get("reasoning") or turn.get("text", "")
            results.append({"question": f"run {number}: {question}", "answer": shown,
                            "passed": not problems, "missing": [[p] for p in problems]})
            print(f"--- run {number}\n{shown}\n" + "\n".join(
                f"  {b.get('start')}–{str(b.get('end'))[11:]} {b.get('title')}"
                for b in (turn.get("plan") or {}).get("blocks", [])))
    elif "--plan" in sys.argv:
        from chat import chat_turn
        from dashboard import demo_sources
        from propose import PROPOSE_PLAN_SCHEMA
        from reader import build_read_tools

        fetch_tasks, fetch_events = demo_sources()
        tasks = fetch_tasks()
        tools = build_read_tools(fetch_events, lambda: tasks)
        events = fetch_events(NOW.date(), NOW.date() + timedelta(days=7))
        results = run_plan_evals(lambda q: chat_turn(client, CONTEXT, state, [], q, model=model, read_tools=tools,
                                                     plan_schema=PROPOSE_PLAN_SCHEMA), events)
    else:
        results = run_evals(lambda question: chat_reply(client, CONTEXT, state, [], question, model=model))
    print(f"model: {model}")
    for row in results:
        mark = "PASS" if row["passed"] else "FAIL"
        print(f"{mark}  {row['question']}")
        if not row["passed"]:
            wanted = "; ".join(" / ".join(spellings) for spellings in row["missing"])
            print(f"      missing: {wanted}")
            print(f"      answer:  {row['answer']}")
    passed = sum(row["passed"] for row in results)
    print(f"{passed}/{len(results)} passed")
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":  # pragma: no cover
    main()
