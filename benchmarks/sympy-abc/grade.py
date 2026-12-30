"""SWE-bench Verified (sympy) grading without Docker: a snapshot of the base commit + a patch + the hidden tests.

  python3 grade.py validate [ids...]   every task: must fail without and pass with the reference patch
Env: BENCH_DIR = scratch folder holding data/sympy.json, cache/sympy.git, py39/ (Python 3.9, mpmath 1.3.0)
"""
import concurrent.futures as cf
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

BENCH = os.environ["BENCH_DIR"]
HERE = os.path.dirname(os.path.abspath(__file__))
PY_BIN = os.path.join(BENCH, "py39", "bin")
TASKS = {t["instance_id"]: t for t in json.load(open(os.path.join(BENCH, "data", "sympy.json")))}
GIT_ENV = {**os.environ, "GIT_AUTHOR_NAME": "bench", "GIT_AUTHOR_EMAIL": "bench@localhost",
           "GIT_COMMITTER_NAME": "bench", "GIT_COMMITTER_EMAIL": "bench@localhost",
           "GIT_AUTHOR_DATE": "2020-01-01T00:00:00Z", "GIT_COMMITTER_DATE": "2020-01-01T00:00:00Z",
           "GIT_CONFIG_GLOBAL": "/dev/null"}


def git(cwd, *a, **k):
    return subprocess.run(["git", "-C", cwd, *a], check=True, capture_output=True, env=GIT_ENV, **k).stdout


def make_tree(task, dest):
    """Fresh one-commit repository at the base commit (no later history to look the fix up in)."""
    if os.path.exists(dest):
        shutil.rmtree(dest)
    os.makedirs(dest)
    tar = subprocess.run(["git", "-C", os.path.join(BENCH, "cache", "sympy.git"), "archive", task["base_commit"]],
                         check=True, capture_output=True).stdout
    subprocess.run(["tar", "-x", "-C", dest], input=tar, check=True)
    git(dest, "init", "-q", "-b", "main")
    git(dest, "add", "-A", "-f")
    git(dest, "commit", "-q", "-m", "base")


def test_files(task):
    return re.findall(r"^diff --git a/\S+ b/(\S+)", task["test_patch"], re.M)


def run_tests(tree, task, timeout=900):
    env = {"PATH": f"{PY_BIN}:/usr/bin:/bin", "HOME": tree, "PYTHONHASHSEED": "0", "LANG": "en_US.UTF-8" if sys.platform == "darwin" else "C.UTF-8",
           "PYTHONWARNINGS": "ignore::UserWarning,ignore::SyntaxWarning"}
    files = [f for f in test_files(task) if "/tests/" in f]
    try:
        out = subprocess.run([os.path.join(PY_BIN, "python"), "bin/test", "-C", "--verbose", *files], cwd=tree,
                             env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {}
    res = {}
    for line in out.stdout.decode("utf-8", "replace").splitlines():
        m = re.match(r"(test_\w+).* (ok|F|E|f|s|X|\[OK\])\s*(?:\[\w+\])?$", line.strip())
        if m:
            res[m[1]] = m[2]
    return res


def grade(task, patch):
    """patch: bytes. Returns resolved + which required tests failed. Test files always come from the benchmark."""
    d = tempfile.mkdtemp(prefix="grade-", dir=BENCH)
    try:
        tree = os.path.join(d, "t")
        make_tree(task, tree)
        if patch.strip():
            git(tree, "apply", "--whitespace=nowarn", "-", input=patch)
        for f in test_files(task):
            try:
                git(tree, "checkout", "HEAD", "--", f)
            except subprocess.CalledProcessError:
                if os.path.exists(os.path.join(tree, f)):
                    os.remove(os.path.join(tree, f))
        git(tree, "apply", "--whitespace=nowarn", "-", input=task["test_patch"].encode())
        res = run_tests(tree, task)
        f2p, p2p = json.loads(task["FAIL_TO_PASS"]), json.loads(task["PASS_TO_PASS"])
        bad = lambda names: [n for n in names if res.get(n) != "ok"]
        return {"resolved": not bad(f2p) and not bad(p2p), "f2p_failed": bad(f2p), "p2p_failed": bad(p2p),
                "tests_seen": len(res)}
    finally:
        shutil.rmtree(d, ignore_errors=True)


def validate_one(tid):
    t, s = TASKS[tid], time.time()
    gold, base = grade(t, t["patch"].encode()), grade(t, b"")
    ok = gold["resolved"] and len(base["f2p_failed"]) == len(json.loads(t["FAIL_TO_PASS"])) and not base["p2p_failed"]
    return {"id": tid, "usable": ok, "gold": gold, "base": base, "secs": round(time.time() - s, 1)}


if __name__ == "__main__":
    ids = sys.argv[2:] or list(TASKS)
    out = os.path.join(BENCH, "validate.jsonl") if sys.argv[2:] else os.path.join(HERE, "results", "validate.jsonl")
    with cf.ThreadPoolExecutor(2) as ex, open(out, "w") as f:
        for r in ex.map(validate_one, ids):
            f.write(json.dumps(r) + "\n")
            f.flush()
            print(r["id"], "ok" if r["usable"] else "UNUSABLE", r["secs"], r["gold"]["f2p_failed"], r["gold"]["p2p_failed"][:5],
                  "base-p2p", r["base"]["p2p_failed"][:3], flush=True)
