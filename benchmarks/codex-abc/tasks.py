"""The four tasks: what the model gets, and the answers the grader checks. The answers never go into a run's folder."""
import json
import os
import random

# --- reference solutions. Every function takes and returns plain JSON values.
SOLUTIONS = {
    "durations": '''import re

UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}


def parse(text):
    t = text.strip().lower()
    neg = t.startswith("-")
    t = t[1:] if neg else t
    if re.fullmatch(r"\\d+", t):
        total = int(t)
    elif re.fullmatch(r"(\\d+d)?(\\d+h)?(\\d+m)?(\\d+s)?", t) and t:
        total = sum(int(n) * UNITS[u] for n, u in re.findall(r"(\\d+)([dhms])", t))
    else:
        return None
    return -total if neg else total
''',
    "ranges": '''def compress(numbers):
    out, run = [], []
    for n in sorted(set(numbers)) + [None]:
        if run and n != run[-1] + 1:
            out += [f"{run[0]}-{run[-1]}"] if len(run) > 2 else [str(x) for x in run]
            run = []
        run.append(n)
    return ",".join(out)
''',
    "csvline": '''def split(line):
    out, cur, quoted, i = [], "", False, 0
    while i < len(line):
        c = line[i]
        if quoted:
            if c == '"' and line[i + 1:i + 2] == '"':
                cur += '"'
                i += 1
            elif c == '"':
                quoted = False
            else:
                cur += c
        elif c == '"' and cur == "":
            quoted = True
        elif c == ",":
            out.append(cur)
            cur = ""
        else:
            cur += c
        i += 1
    return out + [cur]
''',
    "versions": '''def key(v):
    core, _, pre = v.partition("-")
    nums = [int(x) for x in core.split(".")]
    parts = [[0, int(p), ""] if p.isdigit() else [1, 0, p] for p in pre.split(".")] if pre else []
    return [nums + [0] * (3 - len(nums)), 0 if pre else 1, parts]


def compare(a, b):
    x, y = key(a), key(b)
    return (x > y) - (x < y)
''',
    "spiral": '''def walk(grid):
    out, rows = [], [list(r) for r in grid]
    while rows:
        out += rows.pop(0)
        rows = [list(r) for r in zip(*rows)][::-1]
    return out
''',
    "intervals": '''def merge(items):
    out = []
    for a, b in sorted([min(p), max(p)] for p in items):
        if out and a <= out[-1][1]:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out
''',
    "templates": '''import re

FILTERS = {"upper": str.upper, "lower": str.lower, "trim": str.strip, "title": str.title}


def render(text, values):
    def one(m):
        name, *filters = [p.strip() for p in m.group(1).split("|")]
        if name not in values:
            return m.group(0)
        v = str(values[name])
        for f in filters:
            v = FILTERS[f](v) if f in FILTERS else v
        return v
    return re.sub(r"\\{\\{([^{}]*)\\}\\}", one, text)
''',
    "cache": '''from collections import OrderedDict


def simulate(capacity, ops):
    c, out = OrderedDict(), []
    for op in ops:
        if op[0] == "get":
            out.append(c.get(op[1]))
            if op[1] in c:
                c.move_to_end(op[1])
        elif op[0] == "put":
            c[op[1]] = op[2]
            c.move_to_end(op[1])
            if len(c) > capacity:
                c.popitem(last=False)
        else:
            c.pop(op[1], None)
    return out
''',
}
FUNCS = {"durations": "parse", "ranges": "compress", "csvline": "split", "versions": "compare", "spiral": "walk",
         "intervals": "merge", "templates": "render", "cache": "simulate"}
SPECS = {
    "durations": "`parse(text)` turns a duration into seconds. Units `d h m s`, each at most once and in that order (`1h30m`, `2d4s`). "
                 "A bare number is seconds. Surrounding spaces and letter case do not matter. A leading `-` makes it negative. "
                 "Anything else, the empty string included, returns `None`.",
    "ranges": "`compress(numbers)` returns the sorted, de-duplicated integers as text joined by commas. Three or more neighbours become "
              "`first-last`; two neighbours stay separate (`1,2`). An empty list gives an empty string.",
    "csvline": "`split(line)` splits one CSV line into a list of fields. A field that starts with `\"` runs to its closing quote and may "
               "contain commas; `\"\"` inside it is one quote. A quote in the middle of an unquoted field is an ordinary character. "
               "Text after a closing quote is kept (`\"a\"b` is `ab`). Spaces are kept. An empty line is one empty field.",
    "versions": "`compare(a, b)` returns -1, 0 or 1 for versions like `1.2.10` or `1.2.0-rc.1`. Missing numbers count as 0. A pre-release "
                "comes before its release. Pre-release parts are compared from the left: numbers as numbers, text as text, a number "
                "before text; if all shared parts are equal, the shorter one comes first.",
    "spiral": "`walk(grid)` returns the values of a rectangular grid clockwise from the top left corner, spiralling inwards. An empty "
              "grid gives an empty list.",
    "intervals": "`merge(items)` takes pairs of integers, in any order and possibly reversed, and returns sorted `[low, high]` lists "
                 "with overlapping or touching ones merged (`[1,3]` and `[3,5]` touch, `[1,3]` and `[4,5]` do not).",
    "templates": "`render(text, values)` replaces `{{name}}` with the value as text. Filters follow with `|` and run from the left: "
                 "`upper`, `lower`, `trim`, `title`; an unknown filter does nothing. Spaces around names and filters do not matter. A "
                 "name that is not in `values` leaves the placeholder exactly as it was.",
    "cache": "`simulate(capacity, ops)` runs operations on a least-recently-used cache and returns the results of the `get`s (`None` "
             "for a missing key). Operations: `[\"get\", key]`, `[\"put\", key, value]`, `[\"del\", key]`. A `get` that finds its key and "
             "every `put` make that key the most recent. After a `put` the least recent key leaves if there are more than `capacity`.",
}


def args_for(name, r):
    if name == "durations":
        t = "".join(f"{r.randint(0, 99)}{u}" for u in "dhms" if r.random() < .5)
        return [r.choice(["", "-", " "]) + r.choice([t, t, t.upper(), str(r.randint(0, 9999)), t + r.choice(["x", "1h", " 5"]), ""]) + r.choice(["", " "])]
    if name == "ranges":
        return [[r.randint(-5, 30) for _ in range(r.randint(0, 18))]]
    if name == "csvline":
        f = lambda: r.choice(["", "a", "b c", " x ", '"q,r"', '"say ""hi"""', '"a"b', 'in"ner', '""', "7"])
        return [",".join(f() for _ in range(r.randint(1, 6)))]
    if name == "versions":
        v = lambda: ".".join(str(r.randint(0, 11)) for _ in range(r.randint(1, 3))) if r.random() < .3 else f"1.{r.randint(0, 2)}.0"
        w = lambda: v() + r.choice(["", "", "-rc.1", "-rc.2", "-rc.10", "-rc", "-alpha", "-7", "-rc.1.x"])
        return [w(), w()]
    if name == "spiral":
        h, w = r.randint(0, 6), r.randint(1, 7)
        return [[[r.randint(0, 99) for _ in range(w)] for _ in range(h)]]
    if name == "intervals":
        return [[[r.randint(0, 40), r.randint(0, 40)] if r.random() < .3 else [a := r.randint(0, 40), a + r.randint(0, 4)] for _ in range(r.randint(0, 8))]]
    if name == "templates":
        p = lambda: r.choice(["Hi ", "{{name}}", "{{ name | upper }}", "{{city|title}}", "{{gone}}", "{{ gone|upper }}", "{{pad|trim|upper}}", "{{name|shout}}", "{{n}}", "{ x }", ", "])
        return ["".join(p() for _ in range(r.randint(1, 6))), {"name": r.choice(["Ada", "bo"]), "city": "new york", "pad": "  mid ", "n": r.randint(0, 9)}]
    ops = []
    for i in range(r.randint(3, 16)):
        k = r.choice("abcde")
        ops.append(r.choice([["get", k], ["get", k], ["put", k, i], ["put", k, i], ["del", k]]))
    return [r.randint(1, 3), ops]


def call(source, func, args):
    ns = {}
    exec(source, ns)
    return json.loads(json.dumps(ns[func](*args)))


def cases(name, n, seed):
    ns = {}
    exec(SOLUTIONS[name], ns)
    r = random.Random(f"{name}-{seed}")
    out = []
    for _ in range(n):
        a = args_for(name, r)
        out.append([a, json.loads(json.dumps(ns[FUNCS[name]](*json.loads(json.dumps(a)))))])
    return out


CHECK = '''"""python3 check.py [module ...]: runs the cases in cases/<module>.json, one line per case."""
import importlib, json, os, sys, traceback

here = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, here)
names = sys.argv[1:] or sorted(f[:-5] for f in os.listdir(os.path.join(here, "cases")))
passed = failed = 0
for name in names:
    data = json.load(open(os.path.join(here, "cases", name + ".json"), encoding="utf-8"))
    func = getattr(importlib.import_module("pkg." + name), data["function"])
    for i, (args, want) in enumerate(data["cases"]):
        shown = ", ".join(map(repr, args))
        try:
            got = json.loads(json.dumps(func(*args)))
        except Exception as e:
            got = f"{type(e).__name__}: {e}"
        if got == want and type(got) is type(want):
            passed += 1
            print(f"ok   {name}.{data['function']} #{i} ({shown}) -> {want!r}")
        else:
            failed += 1
            print(f"FAIL {name}.{data['function']} #{i} ({shown}) -> got {got!r}, expected {want!r}")
print(f"{passed} passed, {failed} failed")
sys.exit(1 if failed else 0)
'''


def write(root, path, text):
    p = os.path.join(root, path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)


def write_cases(root, names, n):
    for name in names:
        rows = ",\n".join(json.dumps(c) for c in cases(name, n, "shown"))
        write(root, f"cases/{name}.json", '{"function": "%s", "cases": [\n%s\n]}\n' % (FUNCS[name], rows))
    write(root, "check.py", CHECK)
    write(root, "pkg/__init__.py", "")


# --- 1. suite: three modules with one small bug each, 3,600 cases, few failures in the middle of the output
BUGS = {
    "durations": ("        total = int(t)\n", "        return int(t)\n"),
    "versions": ('[0, int(p), ""] if', '[0, 0, p] if'),
    "cache": ("            out.append(c.get(op[1]))\n            if op[1] in c:\n                c.move_to_end(op[1])\n", "            out.append(c.get(op[1]))\n"),
}


def suite(root):
    write_cases(root, BUGS, 1200)
    for name, (good, bad) in BUGS.items():
        assert good in SOLUTIONS[name]
        write(root, f"pkg/{name}.py", f'"""{SPECS[name]}"""\n' + SOLUTIONS[name].replace(good, bad))


# --- 2. build: 900 targets, three mistakes found one after the other, each at the end of a long log
BUILD = '''"""python3 build.py: builds every target of rules.txt in order of its dependencies."""
import sys

rules, order = {}, []
for no, line in enumerate(open("rules.txt", encoding="utf-8"), 1):
    line = line.split("#")[0].strip()
    if line:
        name, _, deps = line.partition(":")
        order.append((name.strip(), deps.split(), no))
done = {}
for i, (name, deps, no) in enumerate(order, 1):
    print(f"[{i:4}/{len(order)}] {name}")
    print(f"           cc -O2 -Iinclude -c src/{name}.c -o obj/{name}.o")
    if name in done:
        sys.exit(f"build error: rules.txt:{no}: {name} was already built from line {done[name]}")
    for d in deps:
        if d not in done:
            sys.exit(f"build error: rules.txt:{no}: {name} needs {d}, which is not built yet")
        if d.split("_")[0] == "app" and not name.startswith("app"):
            sys.exit(f"build error: rules.txt:{no}: {name} must not depend on the app layer ({d})")
    print(f"           ar rcs lib/{name}.a obj/{name}.o ({len(deps)} deps)")
    done[name] = no
print(f"{len(done)} targets built")
'''
BUILD_README = """# Rules
`rules.txt` has one target per line: `name: dependencies`. Order matters: a target comes after everything it needs.
- A name with a spelling mistake is corrected to the target that was meant.
- `core_*` and `util_*` never depend on `app_*`: such a dependency is removed.
- A target defined twice keeps its first definition: the later line is removed.
- Nothing else changes. `build.py` is not edited.
"""


def rules(fixed):
    r, names, lines = random.Random("rules"), [], []
    for i in range(900):
        layer = "core" if i < 300 else "util" if i < 560 else r.choice(["app", "app", "util"])
        near = [n for n in names[-60:] if layer == "app" or not n.startswith("app")]
        name, deps = f"{layer}_{i:04}", sorted(r.sample(near, min(len(near), r.randint(0, 3))))
        names.append(name)
        lines.append([name, deps])
    a = next(l for l in lines[420:] if l[1])
    b = next(l for l in lines[640:] if l[0].startswith("util"))
    app = next(n for n in names[600:] if n.startswith("app"))
    if not fixed:
        a[1][0] = a[1][0].replace("_", "-")
        b[1].append(app)
        lines.insert(850, [lines[700][0], lines[700][1][:1]])
    return "".join(f"{n}: {' '.join(d)}".rstrip() + "\n" for n, d in lines)


def build(root):
    write(root, "build.py", BUILD)
    write(root, "README.md", BUILD_README)
    write(root, "rules.txt", rules(False))


# --- 3. modules: eight modules one after the other, so many requests
def modules(root):
    write_cases(root, SOLUTIONS, 150)
    for i, name in enumerate(SOLUTIONS, 1):
        write(root, f"specs/{i}-{name}.md", f"# pkg/{name}.py\n\n{SPECS[name]}\n")
        write(root, f"pkg/{name}.py", f"def {FUNCS[name]}(*args):\n    raise NotImplementedError\n")


# --- 4. quiet: one small function, next to no output, so the plugin has nothing to save
QUIET = '''import re


def words(text):
    return re.findall(r"[a-z']+", text.lower())


def count(text):
    out = {}
    for w in words(text):
        out[w] = out.get(w, 0) + 1
    return out
'''
QUIET_FIX = '''

def top(text, n, skip=()):
    skipped = {s.lower() for s in skip}
    pairs = [[w, c] for w, c in count(text).items() if w not in skipped]
    return sorted(pairs, key=lambda p: (-p[1], p[0]))[:max(n, 0)]
'''


def quiet(root):
    write(root, "wordcount.py", QUIET)


def quiet_cases():
    r, vocab = random.Random("quiet"), ["The", "the", "cat", "Dog", "don't", "sat", "a", "A", "zebra", "on"]
    out = []
    for _ in range(60):
        a = [" ".join(r.choice(vocab) for _ in range(r.randint(0, 25))) + r.choice([".", "!", ""]), r.randint(-1, 6), r.choice([[], ["the"], ["A", "Cat"]])]
        out.append([a, call(QUIET + QUIET_FIX, "top", a)])
    return out


# name -> (folder maker, prompt, rough guess: requests, tokens each request adds)
TASKS = {
    "suite": (suite, "Run `python3 check.py`. A few cases fail because of bugs in `pkg/`. Fix the bugs so that every case passes. Each "
              "module's docstring says what it should do. Do not edit `check.py` or `cases/`.", 10, 4000),
    "build": (build, "`python3 build.py` stops with an error. Fix `rules.txt`, following README.md, until the build goes through. There may "
              "be more than one mistake. Do not edit `build.py`.", 12, 5000),
    "modules": (modules, "Implement the eight modules in `pkg/`, one after the other, in the order of the files in `specs/`. After each "
                "module run `python3 check.py <module>` and only go on once it passes. At the end run `python3 check.py` for all of "
                "them. Do not edit `check.py` or `cases/`. Use only the standard library.", 28, 2000),
    "quiet": (quiet, "In `wordcount.py` add `top(text, n, skip=())`: the `n` most frequent words of `text` as `[word, count]` lists, most "
              "frequent first and alphabetical when equal. Words in `skip` are left out, whatever their letter case. `n` below 1 gives an "
              "empty list. Leave the existing functions as they are.", 4, 700),
}
