"""D2-079: "ho finito X" marks her open tasks Done, with an undo."""

import pytest

from done_tasks import MARK_DONE_SCHEMA, MAX_DONE, DoneRecord, DoneTask, build_done, describe_done, task_refs

TASKS = [{"id": "a", "title": "Betsy · G00", "status": "In Progress"},
         {"id": "b", "title": "BT-008", "status": "Not Started"},
         {"id": "c", "title": "AMEXIO · BE-07", "status": "Waiting"}]


def test_references_follow_the_order_the_model_sees():
    assert task_refs(TASKS) == {"t1": TASKS[0], "t2": TASKS[1], "t3": TASKS[2]}


def test_the_named_tasks_come_back_in_order_and_once_each():
    assert build_done({"tasks": ["t2", " t1 ", "t2"]}, task_refs(TASKS)) == [TASKS[1], TASKS[0]]


@pytest.mark.parametrize("arguments, message", [
    ({}, "quali task"), ({"tasks": []}, "quali task"), ("t1", "quali task"),
    ({"tasks": ["t9"]}, "non trovo il task 't9'"),
    ({"tasks": ["t1"] * (MAX_DONE + 1)}, f"al massimo {MAX_DONE}"),
])
def test_a_call_that_names_no_open_task_is_refused(arguments, message):
    with pytest.raises(ValueError, match=message):
        build_done(arguments, task_refs(TASKS))


def test_the_answer_lists_what_is_done_and_what_failed():
    record = DoneRecord(id="r1", tasks=[DoneTask(id="a", title="Betsy · G00", status="In Progress")])
    assert describe_done(record) == "Segnato come fatto in Notion:\n• Betsy · G00"
    assert describe_done(record, ["BT-008"]).endswith("Non sono riuscita a segnare:\n• BT-008")


def test_the_tool_takes_only_references():
    parameters = MARK_DONE_SCHEMA["function"]["parameters"]
    assert parameters["required"] == ["tasks"] and parameters["additionalProperties"] is False
