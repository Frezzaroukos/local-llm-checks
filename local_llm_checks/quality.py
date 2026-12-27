"""Ask the quality questions and grade the answers."""

import time
from collections import Counter
from collections.abc import Iterable, Iterator

from local_llm_checks.client import Client, RequestFailed
from local_llm_checks.quality_tasks import Task


def run_quality(client: Client, tasks: Iterable[Task], run_code: bool) -> Iterator[dict]:
    for task in tasks:
        case = {"type": "case", "id": task.id, "category": task.category, "asks": task.asks}
        if task.runs_code and not run_code:
            yield {**case, "outcome": "skipped", "reason": "needs --run-code"}
            continue
        started = time.monotonic()
        try:
            reply = client.chat(task.messages, task.tools)
        except RequestFailed as error:
            yield {**case, "outcome": "error", "reason": str(error)}
            continue
        seconds = round(time.monotonic() - started, 1)
        try:
            passed, reason = task.grade(reply)
        except Exception as error:  # an answer in an odd shape must not stop the run
            passed, reason = False, f"grader stopped with {type(error).__name__}: {error}"
        yield {
            **case,
            "outcome": "passed" if passed else "failed",
            "reason": reason,
            "seconds": seconds,
            "finish_reason": reply.finish_reason,
            "answer": reply.text,
            "calls": reply.calls,
        }


def summarize_quality(cases: list[dict]) -> dict:
    outcomes = Counter(case["outcome"] for case in cases)
    asked = Counter(c["category"] for c in cases if c["outcome"] != "skipped")
    passed = Counter(c["category"] for c in cases if c["outcome"] == "passed")
    return {
        "type": "summary",
        "questions": len(cases),
        **{name: outcomes[name] for name in ("passed", "failed", "error", "skipped")},
        "by_category": {name: f"{passed[name]}/{asked[name]}" for name in asked},
    }
