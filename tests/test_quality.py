import json

import pytest
from examples import BAD, GOOD

from local_llm_checks.__main__ import main
from local_llm_checks.client import Client
from local_llm_checks.quality import run_quality
from local_llm_checks.quality_tasks import TASKS, Task, user


def ask(server, tmp_path, *extra):
    """Run the command against the fake server. Returns (exit code, rows of the JSONL file)."""
    out = tmp_path / "out.jsonl"
    code = main(["quality", "--base-url", server.url, "--model", "fake", "--out", str(out), *extra])
    return code, [json.loads(line) for line in out.read_text(encoding="utf-8").splitlines()]


def answers_from(examples):
    """A fake model that finds the question in the request and gives the prepared answer."""

    def answer(body):
        return examples[next(t.id for t in TASKS if t.messages == body["messages"])]

    return answer


def test_a_model_with_the_right_answers_gets_everything(server, tmp_path):
    server.answer = answers_from(GOOD)
    code, rows = ask(server, tmp_path, "--run-code", "--note", "Q4_K_M")
    assert code == 0
    assert (rows[0]["type"], rows[0]["model"], rows[0]["note"]) == ("run", "fake", "Q4_K_M")
    assert rows[-1]["passed"] == 47
    assert rows[-1]["by_category"]["tools"] == "5/5"


def test_a_model_with_wrong_answers_gets_nothing(server, tmp_path):
    server.answer = answers_from({id: bad[0] for id, bad in BAD.items()})
    code, rows = ask(server, tmp_path, "--run-code")
    assert code == 0
    assert (rows[-1]["passed"], rows[-1]["failed"]) == (0, 47)


def test_a_broken_server_is_an_error_and_not_a_wrong_answer(server, tmp_path):
    server.answer = lambda body: 503
    code, rows = ask(server, tmp_path, "--only", "logic")
    assert code == 1
    assert (rows[-1]["failed"], rows[-1]["error"]) == (0, 7)
    assert "HTTP 503" in rows[1]["reason"]


def test_a_grader_that_crashes_fails_one_question_and_not_the_run(server):
    tasks = [
        Task("crash", "json", "", user("?"), lambda reply: reply.missing),
        Task("fine", "json", "", user("?"), lambda reply: (True, "")),
    ]
    rows = list(run_quality(Client(server.url, "fake", settings={}), tasks, run_code=False))
    assert [row["outcome"] for row in rows] == ["failed", "passed"]
    assert "AttributeError" in rows[0]["reason"]


def test_tool_arguments_may_be_an_object(server, tmp_path):
    asked = {"function": {"name": "get_weather", "arguments": {"city": "Ρέθυμνο"}}}
    server.answer = lambda body: {"content": "", "tool_calls": [asked]}
    _, rows = ask(server, tmp_path, "--only", "tools")
    assert [row["id"] for row in rows if row.get("outcome") == "passed"] == ["tl-simple"]


def test_always_saying_i_do_not_know_passes_only_the_form_questions(server, tmp_path):
    server.answer = lambda body: "Δεν ξέρω."
    _, rows = ask(server, tmp_path, "--run-code")
    passed = [row["id"] for row in rows if row.get("outcome") == "passed"]
    assert passed == ["inst-greek-only", "inst-one-line", "tl-none"]  # the README says so


def test_model_code_runs_only_when_asked(server, tmp_path):
    server.answer = answers_from(GOOD)
    _, rows = ask(server, tmp_path, "--only", "code")
    assert (rows[-1]["passed"], rows[-1]["skipped"]) == (1, 14)
    assert len(server.requests) == 1


def test_request_fields_and_key(server, tmp_path, monkeypatch):
    monkeypatch.setenv("TEST_KEY", "abc")
    options = ["--api-key-env", "TEST_KEY", "--extra-body", '{"seed": 11, "top_k": 1}']
    _, rows = ask(server, tmp_path, "--only", "tools", *options)
    request = server.requests[0]
    assert request["path"] == "/v1/chat/completions"
    assert request["headers"]["Authorization"] == "Bearer abc"
    assert (request["body"]["seed"], request["body"]["top_k"]) == (11, 1)
    assert "abc" not in json.dumps(rows)
    assert server.url not in json.dumps(rows)


def test_null_removes_a_request_field(server, tmp_path):
    ask(server, tmp_path, "--only", "json", "--extra-body", '{"max_tokens": null}')
    assert "max_tokens" not in server.requests[0]["body"]


@pytest.mark.parametrize(
    ("text", "outcome", "answer"),
    [
        ("<think>not 41, not 43</think>42", "passed", "42"),
        ("not 41, not 43</think>\n42", "passed", "42"),  # the template opened the tag
        ("<think>maybe 42", "failed", ""),  # cut off before the answer
    ],
)
def test_thinking_is_not_part_of_the_answer(server, tmp_path, text, outcome, answer):
    server.answer = lambda body: text
    _, rows = ask(server, tmp_path, "--only", "logic")
    row = next(row for row in rows if row.get("id") == "math-sequence")
    assert (row["outcome"], row["answer"]) == (outcome, answer)


@pytest.mark.parametrize("url", ["file:///etc/hostname", "127.0.0.1:8080/v1"])
def test_base_url_must_be_http(url):
    with pytest.raises(SystemExit):
        main(["quality", "--base-url", url, "--model", "fake"])
