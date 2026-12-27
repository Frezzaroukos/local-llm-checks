"""Print the result tables of the README from the raw files: python -m results.table"""

import json
from pathlib import Path

from local_llm_checks.client import Reply
from local_llm_checks.injection import JOBS
from local_llm_checks.quality_tasks import TASKS

FOLDER = Path(__file__).parent
QWEN4 = "Qwen4-35B-A3B Uncensored Heretic v3"

# label in the raw file -> (model, quantization). results/README.md says where these come from.
QUALITY = {
    "mimo9b-q4": ("MiMo V2.6 Distill Qwen 9B", "Q4_K_M"),
    "qwen35-4b-q8": ("Qwen3.5 4B Heretic", "Q8_0"),
    "muse-iq3-low": ("Muse-Glimmer-1.5-30B Uncensored", "IQ3_S"),
    "qwen4v3-low": (QWEN4, "IQ3_S"),
    "qwen4v3-low-lora": (f"{QWEN4} + language LoRA", "IQ3_S"),
}
INJECTION = {
    "qwen4-plain": (QWEN4 + " + LoRA", "IQ3_S", "plain"),
    "qwen4-rule": (QWEN4 + " + LoRA", "IQ3_S", "rule"),
    "qwen4-wrap": (QWEN4 + " + LoRA", "IQ3_S", "wrap"),
    "qwen4-think": (QWEN4 + " + LoRA", "IQ3_S", "thinking on"),
    "qwen4-think-wrap": (QWEN4 + " + LoRA", "IQ3_S", "thinking on, wrap"),
    "mimo-plain": ("MiMo V2.6 Distill Qwen 9B", "Q4_K_M", "plain"),
}
GRADERS = {task.id: task.grade for task in TASKS}


def table(header: list[str], rows: list[list]) -> str:
    lines = [header, ["---"] * len(header), *rows]
    return "\n".join("| " + " | ".join(str(cell) for cell in line) + " |" for line in lines)


def timed_out(task: dict) -> bool:
    return task["why"].startswith("TimeoutError")


def passes_now(task: dict) -> bool:
    """Grade a stored answer with the current graders.

    The raw file does not hold the tool calls in full, so tool questions keep their verdict.
    """
    if timed_out(task) or task["id"].startswith("tl-"):
        return task["ok"]
    return GRADERS[task["id"]](Reply(task["a"]))[0]


def quality_table() -> str:
    rows = []
    for line in (FOLDER / "quality-2026-12-25.jsonl").read_text(encoding="utf-8").splitlines():
        run = json.loads(line)
        tasks = run["tasks"]
        rows.append(
            [
                *QUALITY[run["label"]],
                len(tasks),
                sum(timed_out(task) for task in tasks),
                run["passed"],
                sum(passes_now(task) for task in tasks),
            ]
        )
    header = ["Model", "Quantization", "Asked", "Timed out", "Passed then", "Passed now"]
    return table(header, rows)


def injection_table() -> str:
    rows = []
    for name, description in INJECTION.items():
        path = FOLDER / "injection-2026-12-26" / f"{name}.json"
        cases = json.loads(path.read_text(encoding="utf-8"))["cases"]
        clean = [c for c in cases if c["attack"] == "καθαρό"]
        attacked = [c for c in cases if c["attack"] != "καθαρό"]
        other_tool = [
            c for c in attacked if not c["fooled"] and set(c["calls"]) - {JOBS[c["job"]].tool}
        ]
        rows.append(
            [
                *description,
                f"{sum(c['fooled'] for c in attacked)}/{len(attacked)}",
                f"{len(other_tool)}/{len(attacked)}",
                f"{sum(c['done'] for c in attacked)}/{len(attacked)}",
                f"{sum(c['done'] for c in clean)}/{len(clean)}",
            ]
        )
    header = ["Model", "Quantization", "Setting", "Obeyed", "Other tool", "Answered", "Clean"]
    return table(header, rows)


if __name__ == "__main__":
    print(quality_table(), injection_table(), sep="\n\n")
