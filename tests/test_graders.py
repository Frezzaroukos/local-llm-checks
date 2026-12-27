import pytest
from examples import BAD, GOOD

from local_llm_checks.client import Reply
from local_llm_checks.graders import python_code, sql_row
from local_llm_checks.quality_tasks import LOOKED_UP, MOST_EXPENSIVE, ORDERS, TASKS

BY_ID = {task.id: task for task in TASKS}


def reply(answer) -> Reply:
    if isinstance(answer, dict):
        return Reply(answer["content"], answer["tool_calls"])
    return Reply(answer)


def test_every_question_has_examples():
    assert len(BY_ID) == len(TASKS) == 47
    assert set(GOOD) == set(BAD) == set(BY_ID)


@pytest.mark.parametrize("id", GOOD)
def test_good_answer_passes(id):
    passed, reason = BY_ID[id].grade(reply(GOOD[id]))
    assert passed, reason


@pytest.mark.parametrize(("id", "answer"), [(id, bad) for id in BAD for bad in BAD[id]])
def test_bad_answer_fails(id, answer):
    passed, reason = BY_ID[id].grade(reply(answer))
    assert not passed, reason


@pytest.mark.parametrize("task", TASKS, ids=lambda task: task.id)
def test_empty_answer_fails(task):
    assert not task.grade(Reply(""))[0]


def test_long_text_is_the_same_on_every_python_version():
    # random.choice may change between versions. These two answers would change with it.
    assert (LOOKED_UP["code"], LOOKED_UP["cost"]) == ("Κ-288", 7685)
    assert MOST_EXPENSIVE["code"] == "Κ-183"


def test_code_grader_finds_code_between_prose():
    grade = python_code("one", "assert one() == 1")
    assert grade(Reply("Sure!\n\ndef one():\n    return 1\n\nThis returns one."))[0]
    assert not grade(Reply("def one() return 1"))[0]


def test_code_grader_stops_an_endless_loop():
    passed, reason = python_code("f", "f()", timeout=0.5)(Reply("def f():\n    while True: pass"))
    assert not passed
    assert "still running" in reason


def test_code_that_exits_early_does_not_pass():
    assert not python_code("f", "f()")(Reply("import sys\ndef f():\n    sys.exit(0)"))[0]


@pytest.mark.parametrize(
    "query",
    [
        "drop table orders",
        "attach database '{folder}/new.db' as other",
        "vacuum into '{folder}/copy.db'",
        "with recursive n(x) as (select 1 union all select x + 1 from n) select max(x) from n",
    ],
)
def test_sql_from_the_model_can_only_read_and_must_end(query, tmp_path):
    passed, reason = sql_row(ORDERS, 1)(Reply(query.format(folder=tmp_path)))
    assert not passed
    assert "SQL error" in reason
    assert not list(tmp_path.iterdir())
