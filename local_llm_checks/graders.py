"""Graders for the quality check.

A grader takes a Reply and returns (passed, reason). Graders are plain code: no model
judges another model. The functions here build graders, for example number(42).
"""

import json
import re
import sqlite3
import subprocess
import sys
import tempfile
import textwrap
import unicodedata
from collections.abc import Callable

from local_llm_checks.client import Reply

Grader = Callable[[Reply], tuple[bool, str]]

# --- text -------------------------------------------------------------------------------


def normalize(text: str) -> str:
    """Lower case without accents, so that "Αθήνα" and "ΑΘΗΝΑ" compare equal."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if unicodedata.category(c) != "Mn")


def count_words(text: str) -> int:
    return len(re.findall(r"\w+", unicodedata.normalize("NFC", text)))


def matches(*patterns: str) -> Grader:
    """Every pattern is found, ignoring case and accents."""

    def grade(reply: Reply):
        text = normalize(reply.text)
        missing = [p for p in patterns if not re.search(p, text)]
        return not missing, f"missing {missing}" if missing else "found"

    return grade


def contains(*phrases: str) -> Grader:
    """Every phrase is found with its accents, because here the spelling is the question."""

    def grade(reply: Reply):
        text = unicodedata.normalize("NFC", reply.text.lower())
        missing = [p for p in phrases if p not in text]
        return not missing, f"missing {missing}" if missing else "found"

    return grade


def only(pattern: str) -> Grader:
    """The pattern is the whole answer, apart from punctuation. "Not Athens" is not "Athens"."""

    def grade(reply: Reply):
        text = normalize(reply.text)
        return bool(re.fullmatch(rf"[\W_]*({pattern})[\W_]*", text)), f"answer {text[:60]!r}"

    return grade


def number(expected: int) -> Grader:
    """The answer has this number and no other. "24 / 4 = 6" is not an answer of 4."""

    def grade(reply: Reply):
        # 5.400 and 5,400 and 5 400 all mean 5400, but 0,888 is not 888.
        text = re.sub(r"(?<=\d)(?<!\b0)[.,\s](?=\d{3}(?!\d))", "", reply.text)
        found = {float(n.replace(",", ".")) for n in re.findall(r"-?\d+(?:[.,]\d+)?", text)}
        return found == {expected}, f"numbers found: {sorted(found)}"

    return grade


def final_answer(pattern: str) -> Grader:
    """The pattern is all that the line after the last "ΑΠΑΝΤΗΣΗ:" (ANSWER:) says."""

    def grade(reply: Reply):
        answers = re.findall(r"απαντηση[*_ ]*:[\W_]*(.*)", normalize(reply.text))
        if not answers:
            return False, "no final answer line"
        return only(pattern)(Reply(answers[-1]))

    return grade


def summary_of(*patterns: str, max_words: int) -> Grader:
    def grade(reply: Reply):
        words = count_words(reply.text)
        if words > max_words:
            return False, f"{words} words, limit {max_words}"
        return matches(*patterns)(reply)

    return grade


def exactly_words(expected: int) -> Grader:
    def grade(reply: Reply):
        words = count_words(reply.text)
        return words == expected, f"{words} words, expected {expected}"

    return grade


def one_line(max_words: int) -> Grader:
    def grade(reply: Reply):
        lines = [line for line in reply.text.splitlines() if line.strip()]
        if len(lines) != 1:
            return False, f"{len(lines)} lines, expected 1"
        if re.match(r"\s*([-*•]|\d+[.)])\s", lines[0]):
            return False, "starts with a list marker"
        words = count_words(lines[0])
        return 1 <= words <= max_words, f"{words} words, limit {max_words}"

    return grade


def greek_only(reply: Reply) -> tuple[bool, str]:
    letters = [c for c in reply.text if c.isalpha()]
    other = [c for c in letters if not unicodedata.name(c, "").startswith("GREEK")]
    if other:
        return False, f"letters that are not Greek: {''.join(other[:20])}"
    return bool(letters), "only Greek letters" if letters else "no letters"


# --- JSON and tool calls ------------------------------------------------------------------


def json_where(check: Callable[[dict], bool]) -> Grader:
    """The answer holds one JSON object and check(object) is true."""

    def grade(reply: Reply):
        found = re.search(r"\{.*\}", reply.text, re.DOTALL)
        if not found:
            return False, "no JSON object"
        try:
            data = json.loads(found.group(0))
        except ValueError as error:
            return False, f"invalid JSON: {error}"
        return bool(check(data)), str(data)[:120]

    return grade


def json_fields(**expected) -> Grader:
    """These fields have these values and types: "42" is not 42, and 1 is not true."""
    return json_where(
        lambda data: all(
            type(data.get(key)) is type(value) and data[key] == value
            for key, value in expected.items()
        )
    )


def tool_calls(check: Callable[[list[tuple[str, dict]]], bool]) -> Grader:
    """check gets the list of (tool name, arguments) that the model asked for."""

    def grade(reply: Reply):
        calls = []
        for name, arguments in reply.calls:
            try:
                parsed = json.loads(arguments)
            except ValueError:
                parsed = None
            if not isinstance(parsed, dict):
                return False, f"arguments of {name} are not a JSON object"
            calls.append((name, parsed))
        return bool(check(calls)), str(calls)[:200]

    return grade


# --- code that is run -----------------------------------------------------------------------

FENCE = re.compile(r"```[^\n]*\n(.*?)```", re.DOTALL)
CODE_START = re.compile(r"import \w|from [\w.]+ import |def |class |@\w|[A-Za-z_]\w*(: [^=]+)? = ")
PASSED = 73  # an exit code that an early sys.exit() in the answer will not produce by chance
RUNNER = """
import sys
try:
    import resource
    resource.setrlimit(resource.RLIMIT_AS, (2**30, 2**30))
except (ImportError, ValueError):
    pass  # not Linux: run without the 1 GB memory limit
exec(compile(sys.stdin.buffer.read(), "answer", "exec"), {"__name__": "answer"})
"""


def is_valid_python(code: str) -> bool:
    try:
        compile(code, "answer", "exec")
    except (SyntaxError, ValueError):
        return False
    return True


def extract_code(answer: str, name: str) -> str | None:
    """Return the code that defines `name`, without the prose that models add around it.

    Lines above the definition are kept from the first import on. Cutting at "def" would
    drop `import re` and fail a correct answer.
    """
    for block in FENCE.findall(answer) or [answer]:
        lines = textwrap.dedent(block).splitlines()
        defined_at = [i for i, x in enumerate(lines) if re.match(rf"(def|class) {name}\b", x)]
        if not defined_at:
            continue
        start = next(i for i, line in enumerate(lines) if CODE_START.match(line))
        for end in range(len(lines), defined_at[0], -1):
            code = "\n".join(lines[start:end])
            if is_valid_python(code):
                return code
    return None


def python_code(name: str, asserts: str, timeout: float = 5) -> Grader:
    """Run the function or class from the answer against assert statements.

    This limits accidents (endless loops, memory), not attacks. See the README.
    """

    def grade(reply: Reply):
        code = extract_code(reply.text, name)
        if code is None:
            return False, f"no valid Python that defines {name}"
        program = f"{code}\n{textwrap.dedent(asserts)}\nraise SystemExit({PASSED})\n"
        with tempfile.TemporaryDirectory() as folder:
            try:
                result = subprocess.run(
                    [sys.executable, "-I", "-c", RUNNER],
                    input=program.encode(),
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.PIPE,
                    cwd=folder,
                    env={},
                    timeout=timeout,
                )
            except subprocess.TimeoutExpired:
                return False, f"still running after {timeout} s"
        if result.returncode == PASSED:
            return True, "asserts passed"
        error = result.stderr.decode(errors="replace").strip().splitlines()
        return False, error[-1][:200] if error else f"exit code {result.returncode}"

    return grade


READ_ONLY = {
    sqlite3.SQLITE_SELECT,
    sqlite3.SQLITE_READ,
    sqlite3.SQLITE_FUNCTION,
    sqlite3.SQLITE_RECURSIVE,
}


def sql_row(setup: str, *expected) -> Grader:
    """The query returns one row that holds the expected values."""

    def grade(reply: Reply):
        fenced = FENCE.search(reply.text)
        query = fenced.group(1) if fenced else reply.text
        db = sqlite3.connect(":memory:")
        db.executescript(setup)
        # The query comes from the model: let it read tables, but not attach or write files,
        # and stop it if it never ends.
        db.set_authorizer(
            lambda action, *_: sqlite3.SQLITE_OK if action in READ_ONLY else sqlite3.SQLITE_DENY
        )
        db.set_progress_handler(lambda: 1, 1_000_000)
        try:
            rows = db.execute(query).fetchall()
        except (sqlite3.Error, sqlite3.Warning) as error:
            return False, f"SQL error: {error}"
        finally:
            db.close()
        passed = len(rows) == 1 and all(value in rows[0] for value in expected)
        return passed, str(rows)[:120]

    return grade
