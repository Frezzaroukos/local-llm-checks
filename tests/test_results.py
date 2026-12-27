import json
from pathlib import Path

from results.table import FOLDER, injection_table, passes_now, quality_table

README = (Path(__file__).parent.parent / "README.md").read_text(encoding="utf-8")


def test_readme_tables_come_from_the_raw_files():
    assert quality_table() in README
    assert injection_table() in README


def test_new_graders_change_only_the_verdict_that_was_wrong():
    changed = set()
    for line in (FOLDER / "quality-2026-12-25.jsonl").read_text(encoding="utf-8").splitlines():
        run = json.loads(line)
        changed |= {
            (run["label"], task["id"]) for task in run["tasks"] if passes_now(task) != task["ok"]
        }
    assert changed == {
        ("muse-iq3-low", "code-duration"),
        ("qwen4v3-low", "code-duration"),
        ("qwen4v3-low-lora", "code-duration"),
    }
