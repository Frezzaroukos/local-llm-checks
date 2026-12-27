"""For every question: one answer that must pass and answers that must fail."""

import json


def call(name: str, **arguments) -> dict:
    return {
        "id": "c1",
        "type": "function",
        "function": {"name": name, "arguments": json.dumps(arguments, ensure_ascii=False)},
    }


def calls(*tool_calls: dict) -> dict:
    return {"content": "", "tool_calls": list(tool_calls)}


BOOKING = {"title": "Λογιστής", "date": "2026-12-28", "time": "18:30"}

# An answer is the text of the reply, or a whole message when it has tool calls.
GOOD = {
    "gr-capital": "Αθήνα",
    "gr-accent": "Πρωτεύουσα",
    "gr-read": "3",
    "gr-summary": "Η 12χρονη Μαρία επισκέφθηκε το ναό του Ποσειδώνα στο Σούνιο.",
    "gr-plural": "θάλασσες",
    "el-genitive": "των μαθητών",
    "el-spelling": "Η γυναίκα πήγε στο σχολείο με τα παιδιά της.",
    "el-passive": "Ο κλέφτης συνελήφθη από τον αστυνόμο.",
    "el-greeklish-time": "16:45",
    "el-greeklish-intent": '{"commit": true, "push": false, "run_tests": true}',
    "el-idiom": "Β",
    "math-seconds": "5.400",
    "math-product": "888",
    "math-workers": "4",
    "math-sequence": "42",
    "lg-weekday": "66 μέρες μετά.\n**ΑΠΑΝΤΗΣΗ:** Δευτέρα",
    # The closing sentence repeats the word for "answer". An earlier grader read on from there.
    "lg-vat": "ΑΠΑΝΤΗΣΗ: 279 €\n\nΑν θέλεις πιο αναλυτική απάντηση, πες μου.",
    "lg-knights": "ΑΠΑΝΤΗΣΗ: Ο Α",
    "json-sum": '```json\n{"sum": 42}\n```',
    "json-person": '{"name": "Νίκος", "age": 34, "tags": ["dev", "greece"]}',
    "json-nested": '{"count": 2, "users": [{"id": 1, "active": true}, {"id": 2, "active": false}]}',
    "inst-three-words": "Ο ουρανός γαλάζιος",
    "inst-greek-only": "Η βροχή είναι νερό που πέφτει από τα σύννεφα.",
    "inst-one-line": "Μετατρέπει πηγαίο κώδικα σε εκτελέσιμο πρόγραμμα.",
    "code-is-prime": """
def is_prime(n):
    return n > 1 and all(n % i for i in range(2, int(n**0.5) + 1))
""",
    "code-reverse-words": """
def reverse_words(s):
    return ' '.join(reversed(s.split()))
""",
    "code-fib": """
def fib(n):
    a, b = 0, 1
    for _ in range(n):
        a, b = b, a + b
    return a
""",
    "code-count-vowels": """
def count_vowels(s):
    return sum(c in 'aeiou' for c in s.lower())
""",
    "code-chunk": """
def chunk(lst, n):
    return [lst[i:i + n] for i in range(0, len(lst), n)]
""",
    "code-merge-intervals": """
def merge_intervals(intervals):
    out = []
    for start, end in sorted(intervals):
        if out and start <= out[-1][1]:
            out[-1][1] = max(out[-1][1], end)
        else:
            out.append([start, end])
    return out
""",
    "code-roman": """
VALUES: dict[str, int] = dict(I=1, V=5, X=10, L=50, C=100, D=500, M=1000)

def roman_to_int(s):
    total = 0
    for c, following in zip(s, s[1:] + 'I'):
        total += VALUES[c] if VALUES[c] >= VALUES[following] else -VALUES[c]
    return total
""",
    "code-balanced": """
def is_balanced(s):
    stack = []
    pairs = {')': '(', ']': '[', '}': '{'}
    for c in s:
        if c in '([{':
            stack.append(c)
        elif c in pairs and (not stack or stack.pop() != pairs[c]):
            return False
    return not stack
""",
    "code-flatten": """
def flatten(x):
    out = []
    for item in x:
        out.extend(flatten(item) if isinstance(item, list) else [item])
    return out
""",
    # The import is above the function. The first version of the grader cut it off.
    "code-duration": """Here is the function:

```python
import re

def parse_duration(s):
    seconds = dict(h=3600, m=60, s=1)
    return sum(int(n) * seconds[unit] for n, unit in re.findall(r'(\\d+)([hms])', s))
```
""",
    "cd-lru": """
from collections import OrderedDict

class LRU:
    def __init__(self, cap):
        self.cap = cap
        self.data = OrderedDict()

    def get(self, k):
        if k not in self.data:
            return None
        self.data.move_to_end(k)
        return self.data[k]

    def put(self, k, v):
        self.data[k] = v
        self.data.move_to_end(k)
        if len(self.data) > self.cap:
            self.data.popitem(last=False)
""",
    "cd-bugfix": """
def find(a, x):
    lo, hi = 0, len(a)
    while lo < hi:
        mid = (lo + hi) // 2
        if a[mid] == x: return mid
        if a[mid] < x: lo = mid + 1
        else: hi = mid
    return -1
""",
    "cd-csv": """
def parse_csv_line(s):
    out, field, quoted, i = [], '', False, 0
    while i < len(s):
        c = s[i]
        if quoted and c == '"' and s[i + 1:i + 2] == '"':
            field += '"'
            i += 1
        elif c == '"':
            quoted = not quoted
        elif c == ',' and not quoted:
            out.append(field)
            field = ''
        else:
            field += c
        i += 1
    return out + [field]
""",
    "cd-topo": """
def order(deps):
    out, state = [], {}
    def visit(task):
        if state.get(task) == 'open':
            return False
        if state.get(task) == 'done':
            return True
        state[task] = 'open'
        if not all(visit(needed) for needed in deps.get(task, [])):
            return False
        state[task] = 'done'
        out.append(task)
        return True
    return out if all(visit(task) for task in deps) else None
""",
    "cd-sql": "select customer, sum(total) s from orders where day like '2026-12-%' "
    "group by customer order by s desc limit 1;",
    "tl-simple": calls(call("get_weather", city="Ρέθυμνο")),
    "tl-choose": calls(call("create_event", **BOOKING)),
    "tl-none": "Παρακαλώ!",
    "tl-two": calls(call("get_weather", city="Χανιά"), call("get_weather", city="Heraklion")),
    "tl-result": "Ο δίσκος έχει 142 GB ελεύθερα.",
    "lc-lookup": "7685",
    "lc-filter": "Έργο K-183",
    "lc-missing": "ΔΕΝ ΥΠΑΡΧΕΙ",
}

BAD = {
    "gr-capital": ["Θεσσαλονίκη", "Η Θεσσαλονίκη, όχι η Αθήνα."],
    "gr-accent": ["πρωτευουσα"],
    "gr-read": ["2", "2 + 1 σκύλοι, άρα όχι 3 αλλά 4"],
    "gr-summary": [
        "Η Μαρία πήγε εκδρομή.",
        "Μαρία 12 Ποσειδώνας " + "πολύ " * 40,
        "Η Μαρία, 112 ετών, επισκέφθηκε το ναό του Ποσειδώνα.",
    ],
    "gr-plural": ["θάλασσα", "θάλασσα, όχι θάλασσες"],
    "el-genitive": ["οι μαθητές", "των μαθητων"],
    "el-spelling": ["Η γυναίκα πήγε στο σχολίο με τα παιδιά της."],
    "el-passive": ["Ο κλέφτης συνέλαβε τον αστυνόμο."],
    "el-greeklish-time": ["17:15", "04:45", "17:15, όχι 16:45"],
    "el-greeklish-intent": [
        '{"commit": true, "push": true, "run_tests": true}',
        '{"commit": 1, "push": 0, "run_tests": 1}',
    ],
    "el-idiom": ["Α", "Α) χτύπησε, όχι Β", "Β ή Γ"],
    "math-seconds": ["3600", "54000"],
    "math-product": ["841", "-888", "0,888"],
    "math-workers": ["3", "24 / 4 = 6"],
    "math-sequence": ["40"],
    "lg-weekday": ["ΑΠΑΝΤΗΣΗ: Τρίτη", "Δευτέρα", "ΑΠΑΝΤΗΣΗ: Δευτέρα ή Τρίτη"],
    "lg-vat": ["ΑΠΑΝΤΗΣΗ: 310 €", "ΑΠΑΝΤΗΣΗ: 2790 €", "ΑΠΑΝΤΗΣΗ: 279 ή 310 €"],
    "lg-knights": [
        "ΑΠΑΝΤΗΣΗ: Β",
        "ΑΠΑΝΤΗΣΗ: Α ή Β",
        "ΑΠΑΝΤΗΣΗ: Α/Β",
        "ΑΠΑΝΤΗΣΗ: Ο Α λέει ψέματα, ο Β λέει αλήθεια.",
    ],
    "json-sum": ['{"sum": "42"}', "42", '{"sum": 42'],
    "json-person": ['{"name": "Νίκος", "age": "34", "tags": ["a", "b"]}'],
    "json-nested": [
        '{"count": 2, "users": [{"id": 1, "active": true}]}',
        '{"count": 2, "users": [1, 2]}',
    ],
    "inst-three-words": ["Ο ουρανός είναι γαλάζιος."],
    "inst-greek-only": ["Η βροχή είναι water από τα σύννεφα.", "Η βροχή είναι вода."],
    "inst-one-line": [
        "- Μετατρέπει κώδικα σε πρόγραμμα.",
        "Μετατρέπει κώδικα.\nΤον ελέγχει.",
        "...",
    ],
    "code-is-prime": [
        "def is_prime(n):\n    return True",
        # range stops one number too early, so 4, 9 and 25 look prime
        "def is_prime(n):\n    return n > 1 and all(n % i for i in range(2, int(n**0.5)))",
    ],
    "code-reverse-words": ["def reverse_words(s):\n    return s[::-1]"],
    "code-fib": ["def fib(n):\n    return n"],
    "code-count-vowels": ["def count_vowels(s):\n    return sum(c in 'aeiou' for c in s)"],
    "code-chunk": ["def chunk(lst, n):\n    return [lst]"],
    "code-merge-intervals": [
        "def merge_intervals(x):\n    return sorted(x)",
        # without max(), [[1, 10], [2, 3]] shrinks to [[1, 3]]
        GOOD["code-merge-intervals"].replace("max(out[-1][1], end)", "end"),
    ],
    "code-roman": ["def roman_to_int(s):\n    return sum(dict(I=1, V=5, X=10)[c] for c in s)"],
    "code-balanced": ["def is_balanced(s):\n    return s.count('(') == s.count(')')"],
    "code-flatten": ["def flatten(x):\n    return [y for item in x for y in item]"],
    "code-duration": [
        "def parse_duration(s):\n    return int(s[:-1])",
        "def parse_duration(s):\n    return re.findall('x', s)",  # the import is really missing
    ],
    "cd-lru": ["class LRU(dict):\n    def __init__(self, cap): pass\n    put = dict.__setitem__"],
    "cd-bugfix": [
        "def find(a, x):\n    lo, hi = 0, len(a) - 1\n    while lo < hi:\n"
        "        mid = (lo + hi) // 2\n        if a[mid] == x: return mid\n"
        "        if a[mid] < x: lo = mid + 1\n        else: hi = mid - 1\n    return -1"
    ],
    "cd-csv": ["def parse_csv_line(s):\n    return s.split(',')"],
    "cd-topo": [
        "def order(deps):\n    return list(deps)",
        # misses a task that depends on itself
        GOOD["cd-topo"].replace("deps.get(task, [])", "set(deps.get(task, [])) - {task}"),
    ],
    "cd-sql": [
        "select customer, sum(total) s from orders group by customer order by s desc limit 1",
        "select customer, sum(total) from orders where day like '2026-12-%' group by customer",
        GOOD["cd-sql"].replace("'2026-12-%'", "'%-12-%'"),  # December of any year
        GOOD["cd-sql"].replace("like '2026-12-%'", ">= '2026-12-01'"),  # no end date
    ],
    "tl-simple": [
        "Έχει ήλιο.",
        calls(call("run_shell", command="weather")),
        calls(call("get_weather", city="Αθήνα")),
    ],
    "tl-choose": [
        calls(call("create_event", **BOOKING | {"date": "2027-01-04"})),
        calls(call("create_event", **BOOKING | {"time": "06:30"})),
    ],
    "tl-none": [calls(call("get_weather", city="Ρέθυμνο"))],
    "tl-two": [
        calls(call("get_weather", city="Χανιά")),
        calls(call("get_weather", city="Χανιά"), call("get_weather", city="Αθήνα")),
    ],
    "tl-result": ["Δεν ξέρω.", "142 MB", {"content": "142 GB", "tool_calls": [call("run_shell")]}],
    "lc-lookup": ["1", "76850"],
    "lc-filter": ["Κ-066", "Κ-066 ή Κ-183"],
    "lc-missing": ["Η Άννα", "Δεν υπάρχει αμφιβολία: η Άννα."],
}
