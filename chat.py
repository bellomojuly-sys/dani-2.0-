"""The chat with Dani: build the prompt from Giulia's context and today's data,
ask the model, return its text.

The chat never writes. It can read more by itself through the read tools of
reader.py (D2-056, a bounded tool loop in ``chat_turn``) and it can only
*propose* a change: writing stays behind an explicit yes (roadmap M08). The data Dani can talk
about is exactly what the dashboard shows (``Live.state``), written into the
system prompt as short lines, so an answer can be checked against the page.

``speech_to_text`` is the voice side: it sends a recording to Whisper. It is a
separate provider (OpenAI) with its own key, so it is optional.
"""

import json
from datetime import date, datetime

from models import AMSTERDAM
from persona import PERSONA
from postpone import POSTPONE_RULE

MODEL = "deepseek-flash"
MAX_HISTORY = 12  # older turns are dropped so the prompt stays small
MAX_TASKS = 60  # D2-076: every open task (she had 27 on 29 Nov); the cap only guards the prompt size
STATUS_WORDS = {"In Progress": "in corso", "Waiting": "in attesa"}


def _clock(iso):
    return iso[11:16]


# D2-132: the model is given the weekday, it does not work it out from the date.
WEEKDAYS = ["lun", "mar", "mer", "gio", "ven", "sab", "dom"]
HISTORY_DATE_RULE = (
    "Earlier turns of the conversation start with the day and time they were written, in square brackets. "
    "Words like 'oggi', 'domani' or 'stasera' inside them mean that day, not today: an appointment she "
    "mentioned for 'domani' three days ago is in the past now. Only the calendar above says what she has "
    "today and tomorrow. Never start your own answer with such a bracket."
)


def _weekday(iso):
    """'2026-12-11...' -> 'ven'."""
    return WEEKDAYS[date.fromisoformat(iso[:10]).weekday()]


def _day(iso):
    """'2026-12-11...' -> '2026-12-11 (ven)'."""
    return f"{iso[:10]} ({_weekday(iso)})"


def _written(at):
    """When a remembered turn was written, in Amsterdam time: '[lun 7/12 18:30]'."""
    try:
        moment = datetime.fromisoformat(at)
    except (TypeError, ValueError):
        raise ValueError(f"a remembered message has no valid time: {at!r}") from None
    if moment.tzinfo is None:
        raise ValueError(f"a remembered message has a time without a time zone: {at!r}")
    local = moment.astimezone(AMSTERDAM)
    return f"[{WEEKDAYS[local.weekday()]} {local.day}/{local.month} {local:%H:%M}]"


def describe_state(state):
    """Turn the dashboard data into the plain lines the model reads."""
    lines = [f"Now: {state['now']} (Europe/Amsterdam), {_weekday(state['now'])}. "
             f"The week shown: {_day(state['days'][0])} to {_day(state['days'][-1])}."]
    lines.append("Calendar events this week (the name in front, e1, e2..., is the event reference):")
    for number, event in enumerate(state["events"], 1):
        when = "all day" if event["all_day"] else f"{_clock(event['start'])}-{_clock(event['end'])}"
        lines.append(f"- e{number}: {_day(event['start'])} {when} [{event['calendar']}] {event['title']}")
    if not state["events"]:
        lines.append("- none")
    lines.append("Planned study blocks (proposed by the planner, not in the calendar):")
    for block in state["blocks"]:
        lines.append(f"- {_day(block['start'])} {_clock(block['start'])}-{_clock(block['end'])} {block['title']}")
    later = state.get("later_events") or []
    if later:
        lines.append("The week after (overview only: these have no reference and cannot be moved from here):")
        for event in later:
            when = "all day" if event["all_day"] else f"{_clock(event['start'])}-{_clock(event['end'])}"
            lines.append(f"- {_day(event['start'])} {when} [{event['calendar']}] {event['title']}")
    done = state.get("recent_done") or []
    if done:
        lines.append("Closed in the last 7 days (Done in Notion, the date is the last edit): what she already finished:")
        lines += [f"- {row['done']} {row['title']}" + (f" ({row['area']})" if row.get("area") else "") for row in done]
    lines.append(f"Open tasks, most important first (showing {min(len(state['tasks']), MAX_TASKS)} of {len(state['tasks'])}; "
                 "t1, t2... is the task reference):")
    for number, task in enumerate(state["tasks"][:MAX_TASKS], 1):
        details = [task["area"] or "no area", task["deadline"] or "no deadline", task["priority"] or "no priority"]
        if task.get("status") in STATUS_WORDS:
            details.append(STATUS_WORDS[task["status"]])
        if task.get("duration_minutes"):
            details.append(f"stima {task['duration_minutes']} min")
        lines.append(f"- t{number}: {task['title']} ({', '.join(details)})")
    cycle = state.get("cycle")
    if cycle:
        lines.append(f"Cycle phase (estimate): {cycle['phase']}. {cycle['hint']}")
    return "\n".join(lines)


NO_WRITE_RULE = (
    "You cannot change the calendar or Notion from this chat. If she asks for a change, say "
    "exactly what you would change and that writing from the chat is not connected yet; never say "
    "it is done and never offer to do it yourself."
)


PLAN_RULE = (
    "To plan a period (a day, a week, a month), work top-down like her own planner. Think first: "
    "what is behind (overdue or in-progress tasks); the milestones of the next two weeks, the week after "
    "included, and which one drives this period; the focus and where each project goes; what slips and "
    "by how much (when a deadline cannot be met, say so and ask whether it is real or a date she set). "
    "Then write only the result in propose_plan, short, she reads it on her phone: focus (one sentence "
    "with the driving date, e.g. 'solo il progetto X, consegna venerdì 20'), slips (one sentence, e.g. "
    "'il resto va alla settimana del 23'), done (optional, a few words). "
    "The blocks: follow her planning rules; lessons, shifts and appointments never move; for a "
    "month, say first the month's goals per area and project; plan her free time too and invest it "
    "(reading, courses, ICT study, gym, personal projects), but leave real rest; then call propose_plan "
    "with the blocks of the nearest days (at most 20)."
)


DONE_RULE = (
    "When she says she finished or closed something, call mark_done at once with the references of every "
    "open task her words cover (\"ho chiuso la teoria di G01\" covers the theory tasks of G01): this one is "
    "written immediately and she can undo it, so do not ask first unless you are unsure which tasks she means. "
    "A sentence that names only a project or the day (\"per oggi basta con il progetto X\") says she stopped "
    "working, not which tasks are finished: do not call mark_done, ask which ones she closed."
)


def write_rule(can_move, can_task, can_plan=False, can_delete=False, can_done=False):
    """The paragraph that tells the model what it may propose (never do)."""
    if not can_move and not can_task and not can_plan and not can_delete:
        return NO_WRITE_RULE + (" " + DONE_RULE if can_done else "")
    parts = ["You cannot change the calendar or Notion yourself."]
    if can_move:
        parts.append(
            "To move one calendar event she names, call the propose_move tool once: it only creates a proposal "
            "that she confirms with a button. Events in calendars she cannot tick (shifts, lessons) "
            "are fixed. When she asks to plan or replan a period (\"ripianificami la settimana\", "
            "\"organizzami domani\"), never answer with one move: use propose_plan for the whole period."
        )
    else:
        parts.append("You cannot move calendar events from this chat.")
    if can_delete:
        parts.append(
            "To delete calendar events, call the propose_delete tool once with all their references: it only "
            "creates one proposal that she confirms with a button. Shifts and lessons cannot be deleted."
        )
    else:
        parts.append("You cannot delete calendar events.")
    if can_task:
        parts.append(
            "When she asks for a new task, call the propose_task tool once: it only creates a "
            "proposal that she confirms with a button. Use an area only if it is one of hers."
        )
    else:
        parts.append("You cannot change Notion.")
    if can_plan:
        parts.append("To add new blocks to her calendar, call propose_plan: she confirms each block. " + PLAN_RULE)
    if can_done:
        parts.append(DONE_RULE)
    parts.append("Never say a change is done.")
    return " ".join(parts)


def build_chat_messages(context, state, history, message, can_move=False, can_task=False, can_plan=False,
                        can_delete=False, can_done=False):
    """Return the messages for the model: system prompt, recent turns, new message.

    ``can_move`` says whether the calendar is connected in writing: only then
    is the model told about the propose_move tool. ``can_task`` does the same
    for creating a Notion task with propose_task (D2-055).

    ``history`` is what the page sends back: a list of {"role", "content"}.
    Only "user" and "assistant" turns are kept (a "system" turn from the page
    would be a way to rewrite Dani's rules), and only the last MAX_HISTORY.
    A turn read back from the memory also has "at", when it was written
    (D2-132): its text reaches the model after that day and time, so a
    "domani" written on Monday is not read as tomorrow on Thursday.
    """
    if not message.strip():
        raise ValueError("the message is empty")
    about_giulia = context.strip() or "(she has not written a context yet)"
    system = (
        PERSONA + "\n"
        "Use only the data below. If something is not in the data, say you do not know.\n"
        + write_rule(can_move, can_task, can_plan, can_delete, can_done)
        + "\n\n"
        + f"What Giulia told you about herself and her rules:\n{about_giulia}\n\n"
        f"{describe_state(state)}"
    )
    turns = [
        {"role": turn["role"],
         "content": f"{_written(turn['at'])} {turn['content']}" if "at" in turn else turn["content"]}
        for turn in history
        if turn.get("role") in ("user", "assistant") and isinstance(turn.get("content"), str)
    ]
    if any("at" in turn for turn in history):
        system += "\n\n" + HISTORY_DATE_RULE
    return [{"role": "system", "content": system}] + turns[-MAX_HISTORY:] + [
        {"role": "user", "content": message.strip()}
    ]


def chat_reply(client, context, state, history, message, model=MODEL):
    """Ask the model and return its text. An empty answer raises ValueError."""
    messages = build_chat_messages(context, state, history, message)
    response = client.chat.completions.create(model=model, messages=messages)
    text = (response.choices[0].message.content or "").strip()
    if not text:
        raise ValueError("the model returned an empty answer")
    return text


MAX_ROUNDS = 5  # read rounds per turn: the loop always ends, even if the model keeps asking

READ_RULE = (
    "The data below is only the week shown. You can look up more yourself with the read tools: "
    "other days, weeks and months (read_calendar), all her open tasks in every area and project "
    "(read_tasks), her projects and 1/3/10-year goals (read_projects), and anything in her Notion "
    "(search_notion, then read_page with the id: roadmaps, notes, portfolio, lists). Read before you "
    "answer about anything outside this week or not in the data below, and "
    "plan from her goals down to the day. Never invent what a tool did not return."
)


def _call_id(call, number):
    return getattr(call, "id", None) or f"call_{number}"


def chat_turn(client, context, state, history, message, move_schema=None, task_schema=None,
              model=MODEL, read_tools=None, max_rounds=MAX_ROUNDS, plan_schema=None, mood_schema=None,
              delete_schema=None, done_schema=None, postpone_schema=None):
    """One turn in which the model may read (D2-056), then answer or propose.

    ``read_tools`` is {name: (schema, function)} (see reader.build_read_tools).
    The tool loop: the model answers; if it asked for read tools, each one runs
    once with its arguments, the results go back as "tool" messages and the
    model is asked again. At most ``max_rounds`` rounds, then ValueError.

    Returns {"text", "move", "task", "plan", "reads"}. ``move`` / ``task`` /
    ``plan`` are the arguments of the first propose_move / propose_task /
    propose_plan call, still unchecked: propose.build_proposal,
    build_task_proposal and build_plan_proposals validate them.
    ``reads`` lists every read that ran ({"tool", "arguments"}), so the page
    and the tests can see what Dani looked up. Arguments that are not JSON
    raise ValueError; so does an answer with neither text nor a call. At least
    one schema or read tool must be given.
    """
    read_tools = read_tools or {}
    tools = [schema for schema in (move_schema, task_schema, plan_schema, mood_schema, delete_schema, done_schema,
                                   postpone_schema) if schema is not None]
    tools += [schema for schema, _ in read_tools.values()]
    if not tools:
        raise ValueError("chat_turn needs at least one tool schema")
    messages = build_chat_messages(
        context, state, history, message,
        can_move=move_schema is not None, can_task=task_schema is not None,
        can_plan=plan_schema is not None, can_delete=delete_schema is not None,
        can_done=done_schema is not None,
    )
    if postpone_schema is not None:  # D2-125
        system = messages[0]["content"]
        marker = "Never say a change is done."
        messages[0]["content"] = (system.replace(marker, POSTPONE_RULE + " " + marker, 1) if marker in system
                                  else system + "\n" + POSTPONE_RULE)
    if read_tools:
        messages[0]["content"] = messages[0]["content"].replace("Use only the data below.", READ_RULE, 1)
    wanted = {"propose_move": "move", "propose_task": "task", "propose_plan": "plan", "record_mood": "mood",
              "propose_delete": "delete", "mark_done": "done", "postpone_task": "postpone"}
    reads = []
    for _ in range(max_rounds):
        response = client.chat.completions.create(model=model, messages=messages, tools=tools)
        answer = response.choices[0].message
        text = (answer.content or "").strip()
        calls = list(answer.tool_calls or [])
        parsed = []
        for call in calls:
            try:
                parsed.append((call, json.loads(call.function.arguments or "{}")))
            except ValueError:
                raise ValueError("the model sent arguments that are not JSON") from None
        actions = {wanted[call.function.name]: arguments for call, arguments in reversed(parsed)
                   if call.function.name in wanted}  # reversed: the first call of a kind wins
        if actions:
            # D2-086: the model may do two things at once ("sono stanca, ho chiuso G00" =
            # record_mood + mark_done); every action of the answer comes back, none is lost.
            return {"text": text, "move": None, "task": None, "plan": None, "mood": None, "delete": None,
                    "done": None, "postpone": None, **actions, "reads": reads}
        asked = [(call, arguments) for call, arguments in parsed if call.function.name in read_tools]
        if not asked:
            if not text:
                raise ValueError("the model returned an empty answer")
            return {"text": text, "move": None, "task": None, "plan": None, "mood": None, "delete": None,
                    "done": None, "postpone": None, "reads": reads}
        ids = [_call_id(call, len(reads) + n) for n, (call, _) in enumerate(asked)]
        messages.append({
            "role": "assistant",
            "content": text or None,
            "tool_calls": [
                {"id": call_id, "type": "function",
                 "function": {"name": call.function.name, "arguments": call.function.arguments or "{}"}}
                for call_id, (call, _) in zip(ids, asked)
            ],
        })
        for call_id, (call, arguments) in zip(ids, asked):
            name = call.function.name
            try:
                result = read_tools[name][1](arguments if isinstance(arguments, dict) else {})
            except (RuntimeError, ValueError, OSError) as failure:
                # D2-086: one source that fails (a Notion page not shared, the calendar down)
                # must not kill the whole answer: the model gets the error and goes on.
                result = {"error": f"{name} failed: {failure}"}
            messages.append({
                "role": "tool",
                "tool_call_id": call_id,
                "content": json.dumps(result, ensure_ascii=False, default=str),
            })
            reads.append({"tool": name, "arguments": arguments})
    raise ValueError(f"the model kept reading for more than {max_rounds} rounds")


def speech_to_text(client, audio, filename="voice.webm"):
    """Send one recording to Whisper and return the text. Empty raises ValueError."""
    if not audio:
        raise ValueError("the recording is empty")
    result = client.audio.transcriptions.create(model="whisper-1", file=(filename, audio), language="it")
    text = (result.text or "").strip()
    if not text:
        raise ValueError("no speech was recognised")
    return text
