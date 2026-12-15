"""D2-130: after "ho finito X" one short question, never the week again (her answers of 15 Dec)."""

from datetime import datetime, timedelta

from fastapi.testclient import TestClient

from after_done import (FREE_MINUTES, ask_anticipate, build_anticipate, describe_anticipate, free_minutes, free_today,
                        later_block_today, next_task, say_hours)
from live import Live
from models import AMSTERDAM, Event, Task
from server import create_app
from test_server import FakeTelegram, _post

NOW = datetime(2026, 11, 10, 13, 21, tzinfo=AMSTERDAM)  # a Tuesday
G00 = Task(id="g00", title="Betsy · G00 Foundations", status="In Progress", deadline=NOW.date())
G02 = Task(id="g02", title="Betsy · G02 MCP + RAG", status="Not Started", deadline=(NOW + timedelta(days=5)).date())


def at(day, hour, minute=0):
    return datetime(2026, 11, day, hour, minute, tzinfo=AMSTERDAM)


def event(title, day, start, end, calendar="studio"):
    return Event(calendar=calendar, title=title, start=at(day, *start), end=at(day, *end), uid=f"{title}{day}")


# --- the pure part --------------------------------------------------------------------


def test_the_later_block_is_the_first_block_of_the_task_still_to_come_today():
    events = [event("Betsy · G00 · teoria", 10, (9, 30), (11, 0)),  # already past
              event("Betsy · G02 · building", 10, (14, 0), (15, 0)),  # another task
              event("Betsy · G00 · ripasso", 10, (16, 0), (17, 0)),
              event("Betsy · G00 · esercizi", 10, (15, 0), (16, 0)),
              event("Betsy · G00 · domani", 11, (10, 0), (11, 0)),  # not today
              event("G00 con Olga", 10, (17, 0), (18, 0), calendar="Università")]  # not a study block
    assert later_block_today(G00, events, NOW).title == "Betsy · G00 · esercizi"
    assert later_block_today(G02, events[:1], NOW) is None


def test_free_time_starts_at_the_next_quarter_and_ends_at_20_or_at_16_on_a_shift_day():
    lesson = event("Lezione", 10, (14, 0), (14, 20), calendar="Università")  # leaves 13:30–14:00
    assert free_today([lesson], NOW) == [(at(10, 13, 30), at(10, 14, 0)), (at(10, 14, 30), at(10, 20, 0))]
    shift = event("Werken bij Arizona", 10, (17, 0), (23, 0), calendar="lavoro")
    assert free_today([shift], NOW) == [(at(10, 13, 30), at(10, 16, 0))]
    assert free_minutes([shift], NOW) == 150


def test_less_than_30_minutes_after_now_is_not_free_time():
    assert FREE_MINUTES == 30
    assert free_today([], at(10, 19, 35)) == []  # 19:45–20:00 is only 15 minutes
    assert free_today([], at(10, 19, 25)) == [(at(10, 19, 30), at(10, 20, 0))]
    shift = event("Werken bij Arizona", 10, (17, 0), (23, 0), calendar="lavoro")
    assert free_today([shift], at(10, 16, 5)) == []
    assert free_today([], datetime(2026, 11, 15, 11, 0, tzinfo=AMSTERDAM)) == []  # Sunday


def test_y_is_the_first_task_of_her_order_that_was_not_just_closed():
    assert next_task([G00, G02], {"g00"}) is G02
    assert next_task([G00], {"g00"}) is None


def test_her_yes_moves_the_whole_next_block_when_today_has_room():
    thursday = event("Betsy · G02 · building", 12, (10, 0), (12, 0))
    proposal = build_anticipate(G02, [thursday], NOW, "p1")
    assert (proposal.start, proposal.end) == (at(10, 13, 30), at(10, 15, 30))
    assert proposal.move_key == thursday.key and proposal.shorten_to is None
    assert describe_anticipate(proposal) == "Fatto: «Betsy · G02 · building» spostato a oggi 13:30–15:30, tolto dal 12/11."


def test_a_shorter_free_slot_moves_only_that_much_and_shortens_the_later_block():
    thursday = event("Betsy · G02 · building", 12, (10, 0), (12, 0))
    lesson = event("Lezione", 10, (14, 30), (20, 0), calendar="Università")  # free 13:30–14:30
    proposal = build_anticipate(G02, [thursday, lesson], NOW, "p1")
    assert (proposal.start, proposal.end) == (at(10, 13, 30), at(10, 14, 30))
    assert proposal.shorten_to == at(12, 11, 0)
    assert describe_anticipate(proposal) == ("Fatto: «Betsy · G02 · building» oggi 13:30–14:30; "
                                             "il blocco del 12/11 ora finisce alle 11:00.")


def test_a_task_without_blocks_gets_a_new_block_of_at_most_two_hours_today():
    proposal = build_anticipate(G02, [], NOW, "p1")
    assert proposal.move_key is None and (proposal.start, proposal.end) == (at(10, 13, 30), at(10, 15, 30))
    assert describe_anticipate(proposal) == "Fatto: «Betsy · G02 MCP + RAG» oggi 13:30–15:30."
    assert build_anticipate(G02, [], at(10, 19, 40), "p1") is None  # no free time, no question


def test_the_question_says_the_free_time_in_her_words():
    assert [say_hours(m) for m in (30, 45, 60, 90, 120, 135)] == [
        "30 minuti", "45 minuti", "1 ora", "1 ora e mezza", "2 ore", "2 ore e 15 minuti"]
    assert ask_anticipate(390, "G02") == "Oggi hai ancora 6 ore e mezza di tempo libero: vuoi anticipare «G02»?"


# --- in the app and on Telegram -----------------------------------------------------------


def _rig(tmp_path, calendar, clock=NOW, telegram=None):
    from test_chat import ScriptedChat

    tasks = [G00, G02]
    live = Live(lambda: list(tasks), lambda start, end: [e for e in calendar if start <= e.start.date() < end],
                lambda *a: {"ok": False, "reason": "no model", "priority": None}, clock=lambda: clock)
    live.refresh("all")
    writes, chat = [], ScriptedChat([("", [("mark_done", '{"tasks": ["t1"]}')])])

    def mark(task_id):
        tasks[:] = [t for t in tasks if t.id != task_id]

    def delete(gone):
        writes.append(("delete", gone.title))
        calendar.remove(gone)

    def move(moved, start, end):
        writes.append(("move", moved.title, start, end))
        calendar[calendar.index(moved)] = moved.model_copy(update={"start": start, "end": end})

    def create(title, start, end, description):
        writes.append(("create", title, start, end))
        calendar.append(Event(calendar="studio", title=title, start=start, end=end, uid="new"))
        return "new"

    app = create_app(live, mark, chat, None, None, str(tmp_path / "s.json"), web_dir=None, telegram=telegram,
                     set_status=lambda *a: True, create_block=create, delete_event=delete, move_event=move)
    return TestClient(app), chat, writes


def test_a_later_block_of_x_today_is_asked_about_and_her_yes_removes_it_then_offers_y(tmp_path):
    later = event("Betsy · G00 · esercizi", 10, (15, 0), (16, 0))
    thursday = event("Betsy · G02 · building", 12, (10, 0), (12, 0))
    http, chat, writes = _rig(tmp_path, [later, thursday])
    body = http.post("/api/chat", json={"message": "ho finito G00", "history": []}).json()
    assert body["followup"]["reply"] == "Alle 15:00 avevi ancora «Betsy · G00 · esercizi»: hai finito anche quello?"
    assert writes == [] and len(chat.requests) == 1  # nothing before her yes, the model plans nothing
    done = http.post("/api/confirm", json={"id": body["followup"]["proposal"]["id"]}).json()
    assert writes == [("delete", "Betsy · G00 · esercizi")] and done["read_back"]
    assert done["message"] == "Tolto il blocco delle 15:00."
    assert done["followup"]["reply"] == ("Oggi hai ancora 6 ore e mezza di tempo libero: "
                                         "vuoi anticipare «Betsy · G02 MCP + RAG»?")
    assert http.post("/api/confirm", json={"id": body["followup"]["proposal"]["id"]}).status_code == 404


def test_without_a_later_block_dani_offers_y_and_her_yes_moves_its_thursday_block_to_today(tmp_path):
    thursday = event("Betsy · G02 · building", 12, (10, 0), (12, 0))
    calendar = [thursday]
    http, chat, writes = _rig(tmp_path, calendar)
    body = http.post("/api/chat", json={"message": "ho finito G00", "history": []}).json()
    assert "plan" not in body["followup"] and len(chat.requests) == 1
    assert body["followup"]["reply"].endswith("vuoi anticipare «Betsy · G02 MCP + RAG»?")
    done = http.post("/api/confirm", json={"id": body["followup"]["proposal"]["id"]}).json()
    assert writes == [("move", "Betsy · G02 · building", at(10, 13, 30), at(10, 15, 30))]
    assert [e.start for e in calendar] == [at(10, 13, 30)]  # Thursday no longer has it
    assert done["read_back"] and done["message"].startswith("Fatto: «Betsy · G02 · building» spostato a oggi")
    assert http.post("/api/confirm", json={"id": body["followup"]["proposal"]["id"]}).status_code == 404


def test_a_short_free_slot_creates_todays_part_and_shortens_the_later_block(tmp_path):
    thursday = event("Betsy · G02 · building", 12, (10, 0), (12, 0))
    lesson = event("Lezione", 10, (14, 30), (20, 0), calendar="Università")
    http, _, writes = _rig(tmp_path, [thursday, lesson])
    body = http.post("/api/chat", json={"message": "ho finito G00", "history": []}).json()
    http.post("/api/confirm", json={"id": body["followup"]["proposal"]["id"]})
    assert writes == [("create", "Betsy · G02 · building", at(10, 13, 30), at(10, 14, 30)),
                      ("move", "Betsy · G02 · building", at(12, 10, 0), at(12, 11, 0))]


def test_a_block_changed_after_the_question_is_not_moved(tmp_path):
    thursday = event("Betsy · G02 · building", 12, (10, 0), (12, 0))
    calendar = [thursday]
    http, _, writes = _rig(tmp_path, calendar)
    body = http.post("/api/chat", json={"message": "ho finito G00", "history": []}).json()
    calendar.remove(thursday)
    http.post("/api/refresh", json={"source": "calendar"})
    answer = http.post("/api/confirm", json={"id": body["followup"]["proposal"]["id"]})
    assert answer.status_code == 409 and writes == []


def test_without_free_time_today_there_is_no_question(tmp_path):
    http, chat, writes = _rig(tmp_path, [event("Betsy · G02 · building", 12, (10, 0), (12, 0))], clock=at(10, 19, 40))
    body = http.post("/api/chat", json={"message": "ho finito G00", "history": []}).json()
    assert "followup" not in body and writes == [] and len(chat.requests) == 1


def _telegram_question(tmp_path):
    tg, calendar = FakeTelegram(), [event("Betsy · G00 · esercizi", 10, (15, 0), (16, 0))]
    http, _, writes = _rig(tmp_path, calendar, telegram=tg)
    _post(http, {"message": {"chat": {"id": 42}, "text": "ho finito G00"}})
    text, buttons = tg.sent[-1]
    assert text.endswith("hai finito anche quello?") and [b[0] for b in buttons] == ["Sì", "No"]
    return http, tg, calendar, writes, buttons


def test_on_telegram_no_keeps_the_block_and_says_nothing_more(tmp_path):
    http, tg, calendar, writes, buttons = _telegram_question(tmp_path)
    sent = len(tg.sent)
    _post(http, {"callback_query": {"id": "q", "data": buttons[1][1], "message": {"chat": {"id": 42}}}})
    assert tg.answers[-1] == "Ok, resta com'è." and len(calendar) == 1 and writes == []
    assert [text for text, _ in tg.sent[sent:]] == ["Ok, resta com'è."]


def test_on_telegram_si_removes_the_block_and_sends_the_offer_with_si_no(tmp_path):
    http, tg, calendar, writes, buttons = _telegram_question(tmp_path)
    _post(http, {"callback_query": {"id": "q", "data": buttons[0][1], "message": {"chat": {"id": 42}}}})
    assert writes == [("delete", "Betsy · G00 · esercizi")] and calendar == []
    assert tg.sent[-2][0] == "Tolto il blocco delle 15:00."
    assert tg.sent[-1][0].endswith("vuoi anticipare «Betsy · G02 MCP + RAG»?")
    assert [b[0] for b in tg.sent[-1][1]] == ["Sì", "No"]


def test_a_block_moved_to_another_time_after_the_question_is_not_moved_again(tmp_path):
    thursday = event("Betsy · G02 · building", 12, (10, 0), (12, 0))
    calendar = [thursday]
    http, _, writes = _rig(tmp_path, calendar)
    body = http.post("/api/chat", json={"message": "ho finito G00", "history": []}).json()
    calendar[0] = thursday.model_copy(update={"end": at(12, 11, 0)})  # same key, she shortened it by hand
    http.post("/api/refresh", json={"source": "calendar"})
    assert http.post("/api/confirm", json={"id": body["followup"]["proposal"]["id"]}).status_code == 409
    assert writes == []


def test_a_task_she_put_off_to_a_later_day_is_not_offered(tmp_path):
    from store import UserSettings, write_settings

    write_settings(UserSettings(postponed={"g02": at(12, 0).date()}), str(tmp_path / "s.json"))
    http, _, writes = _rig(tmp_path, [event("Betsy · G02 · building", 12, (10, 0), (12, 0))])
    body = http.post("/api/chat", json={"message": "ho finito G00", "history": []}).json()
    assert "followup" not in body and writes == []
