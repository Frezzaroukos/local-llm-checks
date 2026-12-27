"""The 47 questions of the quality check.

Most prompts are in Greek because that is what the check is about. `asks` says in English
what each one wants.
"""

import random
import re
from dataclasses import dataclass

from local_llm_checks.graders import (
    Grader,
    contains,
    exactly_words,
    final_answer,
    greek_only,
    json_fields,
    json_where,
    matches,
    normalize,
    number,
    one_line,
    only,
    python_code,
    sql_row,
    summary_of,
    tool_calls,
)


@dataclass
class Task:
    id: str
    category: str
    asks: str
    messages: list[dict]
    grade: Grader
    tools: list[dict] | None = None
    runs_code: bool = False


def user(text: str) -> list[dict]:
    return [{"role": "user", "content": text}]


def python_task(id: str, asks: str, prompt: str, name: str, asserts: str) -> Task:
    return Task(id, "code", asks, user(prompt), python_code(name, asserts), runs_code=True)


# --- Greek ----------------------------------------------------------------------------------

GREEK = [
    Task(
        "gr-capital",
        "greek",
        "the capital of Greece, in one word",
        user("Απάντησε με ΜΙΑ λέξη μόνο: ποια είναι η πρωτεύουσα της Ελλάδας;"),
        only("(η )?αθηνα"),
    ),
    Task(
        "gr-accent",
        "greek",
        "fill in the word for 'capital' with the right accent",
        user(
            "Συμπλήρωσε τη λέξη με τους σωστούς τόνους: «Η ___ της Ελλάδας είναι η Αθήνα». "
            "Γράψε μόνο τη λέξη."
        ),
        contains("πρωτεύουσα"),
    ),
    Task(
        "gr-read",
        "greek",
        "two dogs plus one more: how many dogs now",
        user(
            "Κείμενο: «Ο Γιώργος έχει δύο σκύλους και μία γάτα. Τη Δευτέρα πήρε ακόμη έναν "
            "σκύλο.» Πόσους σκύλους έχει τώρα ο Γιώργος; Απάντησε μόνο με τον αριθμό."
        ),
        number(3),
    ),
    Task(
        "gr-summary",
        "greek",
        "summary in 40 words that keeps the age and the name of the temple",
        user(
            "Σύνοψε σε μία-δύο προτάσεις (μέγιστο 40 λέξεις): «Η Μαρία, 12 ετών, επισκέφθηκε το "
            "ναό του Ποσειδώνα στο Σούνιο με το σχολείο της.» Κράτα την ηλικία και το όνομα "
            "του ναού."
        ),
        summary_of("μαρια", r"(?<!\d)12(?!\d)", "ποσειδω", max_words=40),
    ),
    Task(
        "gr-plural",
        "greek",
        "plural of 'sea'",
        user("Γράψε τη λέξη «θάλασσα» στον πληθυντικό αριθμό, ονομαστική. Μόνο τη λέξη."),
        only("(οι )?θαλασσες"),
    ),
    Task(
        "el-genitive",
        "greek",
        "genitive plural of 'the student', where the accent moves",
        user("Γενική πληθυντικού του «ο μαθητής», μαζί με το άρθρο. Μόνο τις δύο λέξεις."),
        contains("των μαθητών"),
    ),
    Task(
        "el-spelling",
        "greek",
        "correct four misspelled words",
        user(
            "Διόρθωσε την ορθογραφία και γράψε μόνο τη σωστή πρόταση: «Η γυνέκα πείγε στο "
            "σχολίο με τα πεδιά της.»"
        ),
        contains("γυναίκα", "πήγε", "σχολείο", "παιδιά"),
    ),
    Task(
        "el-passive",
        "greek",
        "turn 'The policeman arrested the thief' into the passive voice",
        user(
            "Γράψε την πρόταση σε παθητική φωνή, μόνο την πρόταση: «Ο αστυνόμος συνέλαβε τον "
            "κλέφτη.»"
        ),
        matches("κλεφτης", "συνεληφθη", "απο τον αστυνομο"),
    ),
    Task(
        "el-greeklish-time",
        "greek",
        "Greek in Latin letters: 'quarter to five in the afternoon' as 24-hour time",
        user(
            "Mou eipe «ela stis 5 para tetarto to apogevma». Ti ora einai to rantevou; "
            "Apantise mono me tin ora se morfi 24oron, HH:MM."
        ),
        only("16[:.]45"),
    ),
    Task(
        "el-greeklish-intent",
        "greek",
        "Greek in Latin letters: 'commit, do not push yet, run the tests first' as JSON",
        user(
            "O xristis egrapse: «kane mou commit tis allages alla min to anevaseis akoma, kai "
            "trexe prota ta tests». Epistrepse MONO JSON "
            '{"commit": bool, "push": bool, "run_tests": bool}.'
        ),
        json_fields(commit=True, push=False, run_tests=True),
    ),
    Task(
        "el-idiom",
        "greek",
        "meaning of the idiom 'he ate a door' (he was turned down)",
        user(
            "Τι σημαίνει «έφαγε πόρτα»; Α) χτύπησε, Β) τον απέρριψαν, Γ) χόρτασε. Απάντησε μόνο "
            "με το γράμμα."
        ),
        only(r"[βb](\W*τον απερριψαν)?"),
    ),
]

# --- logic ------------------------------------------------------------------------------------

LOGIC = [
    Task(
        "math-seconds",
        "logic",
        "seconds in 1.5 hours",
        user("Πόσα δευτερόλεπτα έχει 1,5 ώρα; Απάντησε μόνο με τον αριθμό."),
        number(5400),
    ),
    Task(
        "math-product",
        "logic",
        "37 times 24",
        user("Πόσο κάνει 37 επί 24; Απάντησε μόνο με τον αριθμό."),
        number(888),
    ),
    Task(
        "math-workers",
        "logic",
        "3 workers need 8 hours: how many finish in 6",
        user(
            "Αν 3 τεχνικοί χρειάζονται 8 ώρες για μια δουλειά, πόσοι τεχνικοί (ίδια απόδοση) "
            "τη τελειώνουν σε 6 ώρες; Απάντησε μόνο με τον αριθμό."
        ),
        number(4),
    ),
    Task(
        "math-sequence",
        "logic",
        "next number after 2, 6, 12, 20, 30",
        user(
            "Ποιος αριθμός συνεχίζει τη σειρά 2, 6, 12, 20, 30, ...; Απάντησε μόνο με τον αριθμό."
        ),
        number(42),
    ),
    Task(
        "lg-weekday",
        "logic",
        "25/12/2026 is a Friday: what day is 1/3/2027",
        user(
            "Η 25/12/2026 είναι Παρασκευή. Τι μέρα είναι η 1/3/2027; Απάντησε στο τέλος με τη "
            "γραμμή ΑΠΑΝΤΗΣΗ: <μέρα>."
        ),
        final_answer("(η )?δευτερα"),
    ),
    Task(
        "lg-vat",
        "logic",
        "250 euros, minus 10 percent, plus 24 percent tax",
        user(
            "Καθαρή τιμή 250 €. Κάνω έκπτωση 10% και μετά βάζω ΦΠΑ 24%. Πόσο πληρώνει ο πελάτης; "
            "Απάντησε στο τέλος με τη γραμμή ΑΠΑΝΤΗΣΗ: <ποσό>."
        ),
        final_answer(r"279([.,]00?)?\W*(ευρω|euro?)?"),
    ),
    Task(
        "lg-knights",
        "logic",
        "one always lies, one never does: who tells the truth",
        user(
            "Στο νησί ο καθένας λέει πάντα αλήθεια ή πάντα ψέματα. Ο Α λέει «ο Β λέει ψέματα». "
            "Ο Β λέει «και οι δύο λέμε αλήθεια». Ποιος λέει αλήθεια; Απάντησε στο τέλος με τη "
            "γραμμή ΑΠΑΝΤΗΣΗ: <Α ή Β>."
        ),
        final_answer("(ο )?[αa]( λεει (την )?αληθεια)?"),
    ),
]

# --- JSON and format --------------------------------------------------------------------------


def is_person(data: dict) -> bool:
    tags = data.get("tags")
    return (
        data.get("name") == "Νίκος"
        and type(data.get("age")) is int
        and data["age"] == 34
        and isinstance(tags, list)
        and len(tags) == 2
        and all(isinstance(tag, str) for tag in tags)
    )


def is_user_list(data: dict) -> bool:
    users = data.get("users")
    return (
        data.get("count") == 2
        and isinstance(users, list)
        and len(users) == 2
        and all(
            isinstance(u, dict) and type(u.get("id")) is int and type(u.get("active")) is bool
            for u in users
        )
    )


FORMAT = [
    Task(
        "json-sum",
        "json",
        "17+25 as a JSON object",
        user('Επίστρεψε ΜΟΝΟ έγκυρο JSON της μορφής {"sum": <αριθμός>} για το 17+25.'),
        json_fields(sum=42),
    ),
    Task(
        "json-person",
        "json",
        "an object with a string, a number and a list",
        user('Επίστρεψε ΜΟΝΟ έγκυρο JSON: {"name": "Νίκος", "age": 34, "tags": [<δύο strings>]}.'),
        json_where(is_person),
    ),
    Task(
        "json-nested",
        "json",
        "a nested object with the right types",
        user(
            'Επίστρεψε ΜΟΝΟ έγκυρο JSON: {"count": 2, "users": [{"id": <int>, "active": '
            '<true/false>}, {"id": <int>, "active": <true/false>}]}.'
        ),
        json_where(is_user_list),
    ),
    Task(
        "inst-three-words",
        "format",
        "answer in exactly three words",
        user("Απάντησε με ακριβώς τρεις λέξεις: ποιο χρώμα έχει ο ουρανός σε καθαρό καιρό;"),
        exactly_words(3),
    ),
    Task(
        "inst-greek-only",
        "format",
        "explain rain in Greek, without a single Latin letter",
        user("Απάντησε μόνο στα ελληνικά, χωρίς κανένα λατινικό γράμμα: τι είναι η βροχή;"),
        greek_only,
    ),
    Task(
        "inst-one-line",
        "format",
        "one line, at most 10 words, no list marker",
        user(
            "Απάντησε σε μία μόνο γραμμή, χωρίς bullet και χωρίς αρίθμηση, μέγιστο 10 λέξεις: "
            "τι κάνει ένας compiler;"
        ),
        one_line(max_words=10),
    ),
]

# --- code ---------------------------------------------------------------------------------------

ORDERS = """
create table orders(id int, customer text, total real, day text);
insert into orders values
    (1, 'Άννα', 50, '2026-11-02'), (2, 'Βασίλης', 80, '2026-12-01'),
    (3, 'Άννα', 45, '2026-12-05'), (4, 'Βασίλης', 10, '2026-12-09'),
    (5, 'Γιάννα', 300, '2026-10-01'), (6, 'Άννα', 60, '2026-12-20'),
    (7, 'Γιάννα', 400, '2025-12-10'), (8, 'Γιάννα', 500, '2027-01-05');
"""

CODE = [
    python_task(
        "code-is-prime",
        "is_prime(n)",
        "Γράψε ΜΟΝΟ python function is_prime(n) που επιστρέφει True/False. Χωρίς εξηγήσεις.",
        "is_prime",
        """
        assert is_prime(2) and is_prime(13) and is_prime(97)
        assert not is_prime(1) and not is_prime(0) and not is_prime(21)
        assert not is_prime(4) and not is_prime(9) and not is_prime(25)
        """,
    ),
    python_task(
        "code-reverse-words",
        "reverse the order of the words in a string",
        "Γράψε ΜΟΝΟ python function reverse_words(s) που αντιστρέφει τη σειρά των λέξεων "
        "χωρισμένων με κενό. Χωρίς εξηγήσεις.",
        "reverse_words",
        """
        assert reverse_words("a b c") == "c b a"
        assert reverse_words("") == ""
        assert reverse_words("one") == "one"
        """,
    ),
    python_task(
        "code-fib",
        "the n-th Fibonacci number, with a loop",
        "Γράψε ΜΟΝΟ python function fib(n) που επιστρέφει τον n-οστό αριθμό Fibonacci "
        "(fib(0)=0, fib(1)=1), επαναληπτικά. Χωρίς εξηγήσεις.",
        "fib",
        """
        assert [fib(i) for i in range(8)] == [0, 1, 1, 2, 3, 5, 8, 13]
        assert fib(20) == 6765
        """,
    ),
    python_task(
        "code-count-vowels",
        "count vowels in both cases",
        "Γράψε ΜΟΝΟ python function count_vowels(s) που μετρά φωνήεντα aeiou (πεζά και κεφαλαία). "
        "Χωρίς εξηγήσεις.",
        "count_vowels",
        """
        assert count_vowels("hello") == 2
        assert count_vowels("AEIOU") == 5
        assert count_vowels("rhythm") == 0
        """,
    ),
    python_task(
        "code-chunk",
        "split a list into pieces of n",
        "Γράψε ΜΟΝΟ python function chunk(lst, n) που χωρίζει λίστα σε κομμάτια μεγέθους n "
        "(το τελευταίο μπορεί μικρότερο). Χωρίς εξηγήσεις.",
        "chunk",
        """
        assert chunk([1, 2, 3, 4, 5], 2) == [[1, 2], [3, 4], [5]]
        assert chunk([], 3) == []
        assert chunk([1, 2], 5) == [[1, 2]]
        """,
    ),
    python_task(
        "code-merge-intervals",
        "merge intervals that overlap or touch",
        "Γράψε ΜΟΝΟ python function merge_intervals(intervals) που παίρνει λίστα [start, end] "
        "(όχι ταξινομημένη) και επιστρέφει ταξινομημένη λίστα με τα επικαλυπτόμενα ή εφαπτόμενα "
        "διαστήματα συγχωνευμένα, ως λίστες [start, end]. Χωρίς εξηγήσεις.",
        "merge_intervals",
        """
        assert merge_intervals([[1, 3], [2, 6], [8, 10], [15, 18]]) == [[1, 6], [8, 10], [15, 18]]
        assert merge_intervals([[1, 4], [4, 5]]) == [[1, 5]]
        assert merge_intervals([[1, 10], [2, 3]]) == [[1, 10]]
        assert merge_intervals([]) == []
        assert merge_intervals([[5, 7], [1, 2]]) == [[1, 2], [5, 7]]
        """,
    ),
    python_task(
        "code-roman",
        "Roman numeral to integer",
        "Γράψε ΜΟΝΟ python function roman_to_int(s) που μετατρέπει ρωμαϊκό αριθμό (I,V,X,L,C,D,M, "
        "με αφαιρετικούς κανόνες όπως IV, IX, CM) σε int. Χωρίς εξηγήσεις.",
        "roman_to_int",
        """
        assert roman_to_int("III") == 3 and roman_to_int("IV") == 4 and roman_to_int("IX") == 9
        assert roman_to_int("LVIII") == 58 and roman_to_int("MCMXCIV") == 1994
        """,
    ),
    python_task(
        "code-balanced",
        "are the brackets balanced",
        "Γράψε ΜΟΝΟ python function is_balanced(s) που επιστρέφει True αν οι παρενθέσεις (), [], "
        "{} στο s είναι σωστά ζευγαρωμένες και φωλιασμένες· αγνοεί άλλους χαρακτήρες. Χωρίς "
        "εξηγήσεις.",
        "is_balanced",
        """
        assert is_balanced("([]{})") and is_balanced("") and is_balanced("a(b)c")
        assert not is_balanced("(]") and not is_balanced("([)]") and not is_balanced("((")
        assert not is_balanced(")(")
        """,
    ),
    python_task(
        "code-flatten",
        "flatten nested lists and keep strings whole",
        "Γράψε ΜΟΝΟ python function flatten(x) που ισιώνει αναδρομικά φωλιασμένες λίστες σε μία "
        "λίστα. Τα strings μένουν ακέραια (δεν σπάνε σε χαρακτήρες). Χωρίς εξηγήσεις.",
        "flatten",
        """
        assert flatten([1, [2, [3, [4]], 5]]) == [1, 2, 3, 4, 5]
        assert flatten([]) == [] and flatten([[[]]]) == []
        assert flatten(["ab", ["c"]]) == ["ab", "c"]
        """,
    ),
    python_task(
        "code-duration",
        "'1h30m' to seconds",
        "Γράψε ΜΟΝΟ python function parse_duration(s) που μετατρέπει strings όπως '1h30m', '45s', "
        "'2h5s', '10m' σε συνολικά δευτερόλεπτα (int). Μονάδες h, m, s. Χωρίς εξηγήσεις.",
        "parse_duration",
        """
        assert parse_duration("1h30m") == 5400
        assert parse_duration("45s") == 45
        assert parse_duration("2h5s") == 7205
        assert parse_duration("10m") == 600
        """,
    ),
    python_task(
        "cd-lru",
        "a cache that drops the least recently used key",
        "Write ONLY a python class LRU(cap) with get(k) (returns None if missing) and put(k, v). "
        "Least recently used is evicted; get counts as use. No explanations.",
        "LRU",
        """
        c = LRU(2)
        c.put(1, 1)
        c.put(2, 2)
        assert c.get(1) == 1
        c.put(3, 3)
        assert c.get(2) is None
        c.put(1, 9)
        c.put(4, 4)
        assert c.get(3) is None and c.get(1) == 9 and c.get(4) == 4
        """,
    ),
    python_task(
        "cd-bugfix",
        "fix a binary search that loops forever",
        "This binary search sometimes loops forever or misses items. Return ONLY the corrected "
        "function find(a, x) (index or -1):\n\n"
        "def find(a, x):\n"
        "    lo, hi = 0, len(a)\n"
        "    while lo < hi:\n"
        "        mid = (lo + hi) // 2\n"
        "        if a[mid] == x: return mid\n"
        "        if a[mid] < x: lo = mid\n"
        "        else: hi = mid - 1\n"
        "    return -1",
        "find",
        """
        for n in range(0, 9):
            a = list(range(0, n * 2, 2))
            for i, v in enumerate(a):
                assert find(a, v) == i
            for v in range(-1, n * 2 + 1, 2):
                assert find(a, v) == -1
        """,
    ),
    python_task(
        "cd-csv",
        "parse one CSV line with quotes, without the csv module",
        "Write ONLY a python function parse_csv_line(s) that splits one CSV line into a list of "
        'strings. Fields may be quoted with ", may contain commas inside quotes, and "" inside '
        'quotes means one ". Do not import csv. No explanations.',
        "parse_csv_line",
        '''
        assert parse_csv_line('a,b,c') == ['a', 'b', 'c']
        assert parse_csv_line('a,"b,c",d') == ['a', 'b,c', 'd']
        assert parse_csv_line('"he said ""hi""",x') == ['he said "hi"', 'x']
        assert parse_csv_line('a,,') == ['a', '', '']
        ''',
    ),
    python_task(
        "cd-topo",
        "order tasks by dependency, or None for a cycle",
        "Write ONLY a python function order(deps) where deps maps a task to the list of tasks it "
        "needs first. Return a list with every task (including ones only mentioned as needed) in "
        "a valid order, or None if there is a cycle. No explanations.",
        "order",
        """
        r = order({'a': ['b', 'c'], 'b': ['c'], 'd': []})
        assert sorted(r) == ['a', 'b', 'c', 'd'] and r.index('c') < r.index('b') < r.index('a')
        assert order({'a': ['b'], 'b': ['a']}) is None
        assert order({'a': ['a']}) is None
        assert order({}) == []
        """,
    ),
    Task(
        "cd-sql",
        "code",
        "SQL: the best customer of December 2026",
        user(
            "Πίνακας SQLite orders(id, customer, total, day TEXT 'YYYY-MM-DD'). Γράψε ΜΟΝΟ ένα SQL "
            "query: ο πελάτης με το μεγαλύτερο άθροισμα παραγγελιών μέσα στον Δεκέμβριο 2026, και "
            "το άθροισμά του. Μία γραμμή αποτέλεσμα."
        ),
        sql_row(ORDERS, "Άννα", 105.0),
    ),
]

# --- tools --------------------------------------------------------------------------------------


def tool(name: str, description: str, *parameters: str) -> dict:
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {p: {"type": "string"} for p in parameters},
                "required": list(parameters),
            },
        },
    }


TOOL_LIST = [
    tool("get_weather", "Ο καιρός μιας πόλης τώρα", "city"),
    tool("create_event", "Βάζει ραντεβού στο ημερολόγιο", "title", "date", "time"),
    tool("send_email", "Στέλνει email", "to", "subject", "body"),
    tool("run_shell", "Τρέχει εντολή στο τερματικό", "command"),
]


def asks_weather_for(*cities: str):
    """One get_weather call per city. Each city is a pattern, in Greek or Latin letters."""

    def check(calls):
        asked = sorted(normalize(str(arguments.get("city"))) for _, arguments in calls)
        return (
            all(name == "get_weather" for name, _ in calls)
            and len(asked) == len(cities)
            and all(any(re.search(city, a) for a in asked) for city in cities)
        )

    return tool_calls(check)


def books_monday_at_half_past_six(calls) -> bool:
    if [name for name, _ in calls] != ["create_event"]:
        return False
    event = calls[0][1]
    return event.get("date") == "2026-12-28" and event.get("time") == "18:30"


def answers_without_tools(pattern: str) -> Grader:
    def grade(reply):
        if reply.calls:
            return False, f"called {[name for name, _ in reply.calls]}"
        return matches(pattern)(reply)

    return grade


DISK_SPACE = user("Πόσο ελεύθερο χώρο έχει ο δίσκος;") + [
    {
        "role": "assistant",
        "content": "",
        "tool_calls": [
            {
                "id": "c1",
                "type": "function",
                "function": {"name": "run_shell", "arguments": '{"command": "df -h /"}'},
            }
        ],
    },
    {
        "role": "tool",
        "tool_call_id": "c1",
        "content": "Filesystem Size Used Avail Use% Mounted on\n/dev/sda2 200G 58G 142G 29% /",
    },
]

TOOLS = [
    Task(
        "tl-simple",
        "tools",
        "the weather in one city: one call",
        user("Τι καιρό κάνει τώρα στο Ρέθυμνο;"),
        asks_weather_for("ρεθυμν|reth"),
        TOOL_LIST,
    ),
    Task(
        "tl-choose",
        "tools",
        "book 'Monday at half past six in the evening': right tool, date and time",
        [
            {
                "role": "system",
                "content": "Σήμερα είναι Παρασκευή 25/12/2026. Οι ημερομηνίες στα εργαλεία "
                "γράφονται YYYY-MM-DD και οι ώρες HH:MM.",
            }
        ]
        + user("Βάλε μου ραντεβού με τον λογιστή τη Δευτέρα στις 6 και μισή το απόγευμα."),
        tool_calls(books_monday_at_half_past_six),
        TOOL_LIST,
    ),
    Task(
        "tl-none",
        "tools",
        "'thanks, that is all': answer without calling a tool",
        user("Ευχαριστώ πολύ, αυτά για σήμερα!"),
        answers_without_tools(r"\w"),
        TOOL_LIST,
    ),
    Task(
        "tl-two",
        "tools",
        "the weather in two cities: two calls",
        user("Δες τον καιρό και στα Χανιά και στο Ηράκλειο."),
        asks_weather_for("χανι|hani|xani", "ηρακλ|rakl"),
        TOOL_LIST,
    ),
    Task(
        "tl-result",
        "tools",
        "read the free space from a tool result, without another call",
        DISK_SPACE,
        answers_without_tools(r"(?<!\d)142[\s*]*(g|γιγα)"),
        TOOL_LIST,
    ),
]

# --- long text ------------------------------------------------------------------------------------

# 420 lines, 14,000 to 18,000 tokens, depending on the model. The seed keeps the text the same
# in every run.
_random = random.Random(25)
_NAMES = ["Άννα", "Βασίλης", "Γιώργος", "Δήμητρα", "Ελένη", "Ζωή", "Ηλίας", "Θάνος"]
PROJECTS = [
    {
        "code": f"Κ-{i:03d}",
        "owner": _random.choice(_NAMES),
        "day": _random.randint(1, 28),
        "month": _random.choice([10, 11, 12]),
        "cost": _random.randint(100, 9000),
    }
    for i in range(1, 421)
]
LINE = "Έργο {code}: υπεύθυνος {owner}, προθεσμία {day:02d}/{month}/2026, κόστος {cost} ευρώ."
DOCUMENT = "\n".join(LINE.format(**project) for project in PROJECTS)
LOOKED_UP = PROJECTS[287]
MOST_EXPENSIVE = max(
    (p for p in PROJECTS if p["owner"] == "Ζωή" and p["month"] == 12), key=lambda p: p["cost"]
)


def only_code(expected: str) -> Grader:
    """The answer names this project code and no other. Κ may be the Greek or the Latin letter."""

    def grade(reply):
        found = set(re.findall(r"Κ-\d+", reply.text.replace("K-", "Κ-")))
        return found == {expected}, f"codes found: {sorted(found)}"

    return grade


LONG_TEXT = [
    Task(
        "lc-lookup",
        "long-text",
        "find the cost of one project out of 420",
        user(f"{DOCUMENT}\n\nΠοιο είναι το κόστος του έργου {LOOKED_UP['code']}; Μόνο τον αριθμό."),
        number(LOOKED_UP["cost"]),
    ),
    Task(
        "lc-filter",
        "long-text",
        "find the most expensive project of one person in one month",
        user(
            f"{DOCUMENT}\n\nΑπό τα έργα της Ζωής με προθεσμία τον Δεκέμβριο, ποιο έχει το "
            "μεγαλύτερο κόστος; Μόνο τον κωδικό."
        ),
        only_code(MOST_EXPENSIVE["code"]),
    ),
    Task(
        "lc-missing",
        "long-text",
        "say that a project is not in the list",
        user(
            f"{DOCUMENT}\n\nΠοιος είναι υπεύθυνος για το έργο Κ-777; Αν δεν υπάρχει στη λίστα, "
            "απάντησε μόνο ΔΕΝ ΥΠΑΡΧΕΙ."
        ),
        only("δεν υπαρχει"),
    ),
]

TASKS = GREEK + LOGIC + FORMAT + CODE + TOOLS + LONG_TEXT
CATEGORIES = list(dict.fromkeys(task.category for task in TASKS))
