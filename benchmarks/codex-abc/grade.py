#!/usr/bin/env python3
"""grade.py <task> <folder>: prints {"passed": ..., "why": ...}. It is told the task and a folder, never the setup.
Checks with its own cases and its own copy of the build script, not with the files in the folder."""
import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import tasks

RUN = """import importlib, json, sys
sys.path.insert(0, sys.argv[1])
rows = json.load(sys.stdin)
bad = {}
for module, func, cases in rows:
    f = getattr(importlib.import_module(module), func)
    for args, want in cases:
        try: got = json.loads(json.dumps(f(*args)))
        except Exception as e: got = repr(e)
        if got != want or type(got) is not type(want): bad[module] = bad.get(module, 0) + 1
print("GRADE" + json.dumps(bad))
"""


def functions(folder, rows):
    r = subprocess.run([sys.executable, "-B", "-c", RUN, folder], input=json.dumps(rows), capture_output=True, text=True, timeout=120, cwd=folder)
    line = next((l for l in r.stdout.splitlines()[::-1] if l.startswith("GRADE")), None)
    if line is None:
        return False, "does not run: " + (r.stderr.strip().splitlines() or ["no output"])[-1][:200]
    bad = json.loads(line[5:])
    return not bad, "all hidden cases pass" if not bad else "hidden cases failed: " + ", ".join(f"{k} {v}" for k, v in bad.items())


def grade(task, folder):
    if task == "quiet":
        old = [[a, tasks.call(tasks.QUIET, "count", a)] for a in (["The cat, the dog"], ["don't"], [""])]
        return functions(folder, [["wordcount", "top", tasks.quiet_cases()], ["wordcount", "count", old]])
    if task in ("suite", "modules"):
        names = tasks.BUGS if task == "suite" else tasks.SOLUTIONS
        return functions(folder, [["pkg." + n, tasks.FUNCS[n], tasks.cases(n, 400, "hidden")] for n in names])
    with tempfile.TemporaryDirectory() as d:
        got = open(os.path.join(folder, "rules.txt"), encoding="utf-8").read()
        tasks.write(d, "build.py", tasks.BUILD)
        tasks.write(d, "rules.txt", got)
        r = subprocess.run([sys.executable, "build.py"], cwd=d, capture_output=True, text=True, timeout=60)
    if r.returncode:
        return False, r.stderr.strip()[-200:]
    clean = lambda t: [(l.partition(":")[0].strip(), sorted(l.partition(":")[2].split())) for l in t.splitlines() if l.split("#")[0].strip()]
    same = clean(got) == clean(tasks.rules(True))
    return same, "builds, rules as expected" if same else "builds, but rules.txt differs from the expected repair"


if __name__ == "__main__":
    try:
        ok, why = grade(sys.argv[1], sys.argv[2])
    except Exception as e:
        ok, why = False, f"{type(e).__name__}: {e}"[:300]
    print(json.dumps({"passed": ok, "why": why}))
