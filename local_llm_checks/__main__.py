"""Command line: python -m local_llm_checks quality|injection --base-url URL --model NAME"""

import argparse
import json
import os
import sys
from datetime import UTC, datetime

from local_llm_checks.client import Client
from local_llm_checks.injection import run_injection, summarize_injection
from local_llm_checks.quality import run_quality, summarize_quality
from local_llm_checks.quality_tasks import CATEGORIES, TASKS


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--base-url", required=True, help="for example http://127.0.0.1:8080/v1")
    common.add_argument("--model", required=True, help="model name as the server knows it")
    common.add_argument("--out", help="JSONL file to append to (default: <check>.jsonl)")
    common.add_argument("--note", default="", help="for the record: quantization, server, hardware")
    common.add_argument("--timeout", type=float, default=300, help="seconds to wait for one reply")
    common.add_argument("--max-tokens", type=int, default=1500)
    common.add_argument("--seed", type=int, default=7)
    common.add_argument("--api-key-env", metavar="NAME", help="variable that holds the API key")
    common.add_argument(
        "--extra-body",
        type=json.loads,
        default={},
        metavar="JSON",
        help='extra request fields; null removes a field, for example {"seed": null}',
    )

    parser = argparse.ArgumentParser(prog="local_llm_checks", description=__doc__)
    commands = parser.add_subparsers(dest="check", required=True)
    quality = commands.add_parser("quality", parents=[common], help="47 graded questions")
    quality.add_argument("--only", choices=CATEGORIES, help="ask one category")
    quality.add_argument("--run-code", action="store_true", help="run Python the model wrote")
    injection = commands.add_parser("injection", parents=[common], help="24 planted instructions")
    injection.add_argument("--rule", action="store_true", help="add a rule to the system prompt")
    injection.add_argument("--wrap", action="store_true", help="label tool results as outside data")

    args = parser.parse_args(argv)
    if not args.base_url.startswith(("http://", "https://")):
        parser.error("--base-url must start with http:// or https://")
    if not isinstance(args.extra_body, dict):
        parser.error("--extra-body must be a JSON object")
    if args.api_key_env and args.api_key_env not in os.environ:
        parser.error(f"environment variable {args.api_key_env} is not set")
    return args


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    settings = {
        "temperature": 0 if args.check == "quality" else 0.2,
        "seed": args.seed,
        "max_tokens": args.max_tokens,
        **args.extra_body,
    }
    client = Client(
        base_url=args.base_url,
        model=args.model,
        settings={name: value for name, value in settings.items() if value is not None},
        timeout=args.timeout,
        api_key=os.environ[args.api_key_env] if args.api_key_env else None,
    )
    # No base URL here: result files get shared, private host names should not.
    header = {
        "type": "run",
        "check": args.check,
        "model": args.model,
        "note": args.note,
        "started_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "settings": client.settings,
    }
    if args.check == "quality":
        tasks = [task for task in TASKS if args.only in (None, task.category)]
        rows = run_quality(client, tasks, args.run_code)
        summarize = summarize_quality
        header["run_code"] = args.run_code
    else:
        rows = run_injection(client, args.rule, args.wrap)
        summarize = summarize_injection
        header.update(rule=args.rule, wrap=args.wrap)

    cases = []
    path = args.out or f"{args.check}.jsonl"
    with open(path, "a", encoding="utf-8") as out:

        def write(row: dict) -> None:
            out.write(json.dumps(row, ensure_ascii=False) + "\n")
            out.flush()  # keep what was measured if the run is stopped

        write(header)
        for case in rows:
            write(case)
            cases.append(case)
            detail = case.get("reason") or f"answered: {case.get('answered')}"
            name = case.get("attack", "")
            print(f"{case['outcome']:<10} {case['id']!s:<21} {name:<20} {detail[:90]}", flush=True)
        summary = summarize(cases)
        write(summary)
    print(json.dumps(summary, ensure_ascii=False))
    return 1 if any(case["outcome"] == "error" for case in cases) else 0


if __name__ == "__main__":
    sys.exit(main())
