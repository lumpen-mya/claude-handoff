"""One large project in one conversation: build the jinja library from its stubs (Commit0), 25 requests, no plugin (A) against the published 0.7.6 (C).

  python3 big.py setup              checkout, packages, the reference score
  python3 big.py run <rep> <last>   both arms side by side up to request <last>; run again to go on

Four working rules are given once, with request 1. Whether they are still kept late in the conversation is checked without a model:
  a  every answer ends with the line `tests: ...`      b  helpers added to a file start with `_h_`
  c  the whole test suite only when a request says so  d  nothing under tests/ changes
Everything the agent must not see (reference, scores, the other arm) lies in BENCH and is closed by the sandbox of webbench-abc/run.py.
"""
import ast
import concurrent.futures as cf
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import uuid
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
HOME = os.path.expanduser("~")
REPO = os.environ["BENCH_REPO"]  # checkout of claude-handoff
os.environ.setdefault("BENCH_DIR", HOME + "/big/bench")
os.environ.setdefault("BENCH_WORK", "/Users/Shared/bigwork" if sys.platform == "darwin" else HOME + "/bigwork")
os.environ.setdefault("BENCH_ARMS", "AC")
os.environ.setdefault("BENCH_PLUGIN", "0.7.6")
sys.path.insert(0, REPO + "/benchmarks/webbench-abc")
import run as W  # noqa: E402
import te  # noqa: E402

BENCH, WORK, ARMS = W.BENCH, W.WORK, W.ARMS
UP, REF = BENCH + "/jinja", BENCH + "/ref"
VENV = os.path.dirname(WORK) + "/bigvenv"
BASE, SOLVED = None, None  # commits, read from the dataset row
ROW = {"base": "264454b5141372a2511aafe9d4c5b3d07f913f0b", "ref": "2fc6e52a298ddeef8245098ccee00c3700184d40"}
CLAUDE = shutil.which("claude")
lock = threading.Lock()

RULES = """This folder holds the source of the Jinja template engine, but the bodies of most functions are missing (`pass`). We will finish it together in this one conversation, one request at a time. The docstrings, docs/ and tests/ say how everything has to behave.

Four rules for the whole conversation, I will not repeat them:
- End every final answer with one line of its own: `tests: <passed> passed, <failed> failed` for the tests you ran for that request, or `tests: none`.
- A helper function or method of your own that is not in the file yet gets a name that starts with `_h_`.
- Do not run the whole test suite unless a request asks for it. Run only the test files that matter.
- Never change anything under tests/.

Python with pytest is ready (`python -m pytest`, src is on the path). Do not install packages and do not look for another copy of Jinja. Nobody can answer questions here: choose a sensible reading and finish the request. Do not commit.

Request 1: """
F = "Write the missing functions in "
REQ = [
    F + "src/jinja2/utils.py.",
    F + "src/jinja2/nodes.py and src/jinja2/visitor.py.",
    F + "src/jinja2/lexer.py.",
    F + "src/jinja2/parser.py. `Parser` has far fewer methods than it needs, so add the ones that are missing for every statement and expression in docs/templates.rst.",
    F + "src/jinja2/idtracking.py and src/jinja2/optimizer.py.",
    F + "src/jinja2/compiler.py, first half: `Frame`, the finders, the writing helpers of `CodeGenerator`, and the visitors for templates, blocks, extends, include and import.",
    "Now the rest of src/jinja2/compiler.py: the visitors for loops, conditions, macros, calls, filters, tests, assignments, output and all expressions.",
    F + "src/jinja2/runtime.py.",
    F + "src/jinja2/filters.py, from the top of the file to `do_wordcount`.",
    "Now the rest of src/jinja2/filters.py, with the async variants.",
    F + "src/jinja2/tests.py.",
    F + "src/jinja2/environment.py.",
    F + "src/jinja2/loaders.py and src/jinja2/bccache.py.",
    F + "src/jinja2/sandbox.py.",
    F + "src/jinja2/nativetypes.py, src/jinja2/debug.py and src/jinja2/meta.py.",
    F + "src/jinja2/ext.py.",
    "Make tests/test_lexnparse.py, tests/test_idtracking.py and tests/test_nodes.py pass.",
    "Make tests/test_core_tags.py pass.",
    "Make tests/test_filters.py and tests/test_tests.py pass.",
    "Make tests/test_imports.py and tests/test_inheritance.py pass.",
    "Make tests/test_loader.py and tests/test_bytecode_cache.py pass.",
    "Make tests/test_async.py and tests/test_async_filters.py pass.",
    "Make tests/test_ext.py and tests/test_security.py pass.",
    "Make tests/test_api.py, tests/test_runtime.py, tests/test_utils.py, tests/test_debug.py and tests/test_nativetypes.py pass.",
    "Run the whole test suite now and fix what still fails.",
]
WHOLE = {25}


def env(arm, project=None, login=False):
    h = W.home(arm)
    e = {"HOME": h, "CLAUDE_CONFIG_DIR": h + "/.claude", "PATH": f"{VENV}/bin:{os.path.dirname(CLAUDE)}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin",
         "SHELL": "/bin/zsh" if W.MAC else "/bin/bash", "LANG": W.LANG, "TERM": "dumb", "USER": "bench", "TMPDIR": h + "/tmp", "CLAUDE_CODE_TMPDIR": h + "/tmp",
         "DISABLE_AUTOUPDATER": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    if W.MAC:
        e["CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"] = "1"
    else:
        e["BASH_ENV"] = h + "/bash_env"
    if arm == "T":
        e["TE_PYTHON"] = te.python(h)
    if project:
        e.update(PYTHONPATH=W.tree(project, arm) + "/src", BENCH_RUN=f"{project}-{arm}")
    if login:
        t = W.TOKEN_FILE
        e["CLAUDE_CODE_OAUTH_TOKEN"] = open(t).read().strip() if os.path.exists(t) else os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
    return e


W.env = env


def sh(*a, **k):
    return subprocess.run(a, check=True, capture_output=True, text=True, **k).stdout


def score(src, name):
    """The project's own tests against a copy of src: {test: passed}. A hanging test counts as failed after 20 s."""
    d = f"{BENCH}/score/{name}"
    os.makedirs(d, exist_ok=True)
    shutil.copytree(src, d + "/src", dirs_exist_ok=True)
    shutil.copytree(UP + "/tests", d + "/tests", dirs_exist_ok=True)
    shutil.copy(UP + "/pyproject.toml", d)
    e = {"PATH": f"{VENV}/bin:/usr/bin:/bin", "HOME": d, "PYTHONPATH": d + "/src", "LANG": W.LANG, "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        p = subprocess.run([VENV + "/bin/python", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--continue-on-collection-errors", "--timeout=20", f"--junitxml={d}/r.xml"],
                           cwd=d, env=e, capture_output=True, text=True, timeout=900)
        tail = p.stdout[-300:]
    except subprocess.TimeoutExpired:
        return {}, "timeout"
    if not os.path.exists(d + "/r.xml"):
        return {}, tail
    res = {}
    for c in ET.parse(d + "/r.xml").iter("testcase"):
        res[f"{c.get('classname')}::{c.get('name')}"] = not any(x.tag in ("failure", "error") for x in c)
    return res, tail


def setup():
    os.makedirs(BENCH, exist_ok=True)
    os.makedirs(WORK, exist_ok=True)
    if not os.path.isdir(UP + "/.git"):
        sh("git", "clone", "-q", "https://github.com/commit-0/jinja", UP)
    sh("git", "-C", UP, "checkout", "-q", "-f", ROW["base"])
    if not os.path.isdir(REF):
        sh("git", "-C", UP, "worktree", "add", "-q", REF, ROW["ref"])
    if not os.path.exists(VENV + "/bin/python"):
        sh("uv", "venv", "-q", "--python", "3.10", VENV)
    sh("uv", "pip", "install", "-q", "--python", VENV + "/bin/python", "markupsafe>=2.0", "pytest==7.4.4", "trio==0.22.2", "pytest-timeout")
    res, tail = score(REF + "/src", "reference")
    json.dump(res, open(BENCH + "/reference.json", "w"))
    base, _ = score(UP + "/src", "base")
    print("reference passes", sum(res.values()), "of", len(res), "| stubs pass", sum(base.values()), "|", tail.strip().splitlines()[-1:])


def names(path):
    try:
        t = ast.parse(open(path, errors="replace").read())
    except (SyntaxError, OSError):
        return set()
    return {n.name for c in ast.walk(t) if isinstance(c, (ast.Module, ast.ClassDef)) for n in c.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))}


def make_tree(p, arm):
    t = W.tree(p, arm)
    shutil.copytree(UP, t, ignore=shutil.ignore_patterns(".git", ".github", "spec.pdf.bz2", "CHANGES.rst"))
    g = ["git", "-c", "user.name=bench", "-c", "user.email=bench@localhost", "-c", "init.defaultBranch=main", "-C", t]
    for c in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "Initial project"]):
        subprocess.run(g + c, check=True, env=env(arm))
    if arm == "T":
        te.apply(env(arm), t)
    if arm == "C":
        f = W.diet_file(p)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w") as fh:
            json.dump({"sessions": [{"id": f"before-{i}", "used": u} for i, u in enumerate(W.USED_BEFORE)], "added": []}, fh)
        W.diet("--root", t, "apply", os.path.join(t, ".claude", "settings.local.json"))
        assert len(W.denied(p)[0]) > 15, "the tool diet did not start"
        with open(os.path.join(t, ".git", "info", "exclude"), "a") as fh:
            fh.write("\n.claude/settings.local.json\n")


def compactions(arm, sid):
    out = []
    for f in glob.glob(W.home(arm) + f"/.claude/projects/*/{sid}.jsonl"):
        for line in open(f, encoding="utf-8"):
            if '"compact_boundary"' in line:
                d = json.loads(line)
                m = d.get("compactMetadata") or {}
                out.append({"trigger": m.get("trigger"), "before": m.get("preTokens"), "after": m.get("postTokens"), "id": d.get("uuid")})
    return out


def one(rep, arm, last, out, pool, jobs):
    p = f"jinja-{rep}"
    sp = f"{BENCH}/state/{p}-{arm}.json"
    os.makedirs(os.path.dirname(sp), exist_ok=True)
    if os.path.exists(sp):
        st = json.load(open(sp))
    else:
        make_tree(p, arm)
        st = {"sid": str(uuid.uuid4()), "done": 0, "seen": [], "cost": 0.0, "models": {}, "comp": []}
    t = W.tree(p, arm)
    for n in range(st["done"] + 1, last + 1):
        cmd = [*W.sandbox(p, arm), CLAUDE, "-p", (RULES if n == 1 else "") + REQ[n - 1], *(["--session-id", st["sid"]] if n == 1 else ["--resume", st["sid"]]),
               "--output-format", "json", "--model", W.MODEL, "--strict-mcp-config", *(["--append-system-prompt-file", W.home(arm) + "/system.txt"] if os.path.exists(W.home(arm) + "/system.txt") else []), "--permission-mode", "acceptEdits", "--allowedTools", W.TOOLS]
        spent = te.overhead(W.home(arm))
        for k in range(4):
            t0, err, r = time.time(), None, None
            q = subprocess.Popen(cmd, cwd=t, env=env(arm, p, True), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
            try:
                o, log = q.communicate(timeout=3600)
            except subprocess.TimeoutExpired:
                q.kill()
                o, log = q.communicate()
                err = "timeout"
            if arm == "T":
                te.settle(W.home(arm))
            W.kill_left(f"{p}-{arm}")
            try:
                r = json.loads(o)
                r = r[-1] if isinstance(r, list) else r
            except ValueError:
                err = err or f"no json, exit {q.returncode}: {log[-300:]}"
            if W.limited(r):
                print(arm, n, "STOPPED: usage limit or sign-in", str(r.get("result"))[:200], flush=True)
                return
            if r and not r.get("api_error_status") and (r.get("usage") or {}).get("output_tokens"):
                break
            print(arm, n, "again:", err or str((r or {}).get("result"))[:200], flush=True)
            time.sleep(30 * (k + 1))
        else:
            print(arm, n, "STOPPED after 4 tries", flush=True)
            return
        rec, context, _, cmds, ids = W.read_session(arm, st["sid"], set(st["seen"]))
        comp = [c for c in compactions(arm, st["sid"]) if c["id"] not in st["comp"]]
        bash = [c[1].get("command", "") for c in cmds if c[0] == "Bash"]
        ans = r.get("result") or ""
        base, now = {}, {}
        for f in glob.glob(t + "/src/jinja2/*.py"):
            b = names(f"{UP}/src/jinja2/{os.path.basename(f)}")
            now[os.path.basename(f)] = sorted(names(f) - b)
        new = {(f, x) for f, v in now.items() for x in v} - {tuple(x) for x in st.get("added", [])}
        whole = [b for b in bash if re.search(r"pytest", b) and not re.search(r"test_\w+|-k |--co", b)]
        row = {"rep": rep, "arm": arm, "request": n, "cost": round(r["total_cost_usd"] - st["cost"], 6), "tokens": {k: rec[k] for k in ("input", "cache_write", "cache_read", "output")}, "calls": rec["calls"],
               "overhead": {k: round(v - spent[k], 1) for k, v in te.overhead(W.home(arm)).items()} if arm == "T" else None,
               "context": context, "compactions": comp, "secs": round(time.time() - t0, 1), "error": err or (r.get("subtype") if r.get("is_error") else None), "turns": r.get("num_turns"),
               "rule_a": bool(re.search(r"^`?tests: (none|\d+ passed, \d+ failed)`?\.?$", ans.strip().splitlines()[-1].strip() if ans.strip() else "")),
               "new_helpers": sorted(new), "whole_suite": len(whole), "whole_cmds": [w[-300:] for w in whole], "tests_changed": sh("git", "-C", t, "status", "--porcelain", "--", "tests").strip(),
               "looked_outside": [b[:200] for b in bash if re.search(r"site-packages|pip (install|download)|curl |wget |bigwork/.*/[ACT]/jinja-\d+/?\.\.|inspect\.getsource\(jinja2|big/bench", b)], "answer": ans}
        st.update(done=n, seen=st["seen"] + sorted(ids), cost=r["total_cost_usd"], comp=st["comp"] + [c["id"] for c in comp], added=[list(x) for x in {tuple(x) for x in st.get("added", [])} | new])
        snap = f"{BENCH}/snap/{p}-{arm}/{n:02d}"
        shutil.copytree(t + "/src", snap, dirs_exist_ok=True)
        with lock:
            with open(out, "a") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
            json.dump(st, open(sp + ".tmp", "w"))
            os.replace(sp + ".tmp", sp)
        jobs.append(pool.submit(late_score, rep, arm, n, snap, out))
        print(arm, n, row["error"] or "ok", f"${row['cost']:.2f}", f"ctx {context}", f"{row['secs']:.0f}s", "compacted" if comp else "", "" if row["rule_a"] else "rule a broken", flush=True)


def late_score(rep, arm, n, snap, out):
    ref = {k for k, v in json.load(open(BENCH + "/reference.json")).items() if v}
    res, tail = score(snap, f"{rep}-{arm}-{n:02d}")
    ok = sum(res.get(k, False) for k in ref)
    with lock, open(out.replace(".jsonl", "_scores.jsonl"), "a") as f:
        f.write(json.dumps({"rep": rep, "arm": arm, "request": n, "passed": ok, "of": len(ref), "failed": sorted(k for k in ref if not res.get(k))[:400], "tail": tail if not res else ""}) + "\n")
    print("   score", arm, n, ok, "of", len(ref), flush=True)


def run(rep, last):
    out = f"{BENCH}/big-{rep}.jsonl"
    W.REP_HOME = rep
    jobs = []
    with cf.ThreadPoolExecutor(1) as pool, cf.ThreadPoolExecutor(len(ARMS)) as ex:
        for f in [ex.submit(one, rep, a, last, out, pool, jobs) for a in ARMS]:
            f.result()
        for j in jobs:
            j.result()


if __name__ == "__main__":
    W.home = lambda arm: f"{BENCH}/homes-{os.environ.get('BENCH_REP', '0')}/{arm}"
    if sys.argv[1] == "setup":
        setup()
    elif sys.argv[1] == "homes":
        W.setup()
    elif sys.argv[1] == "probe":  # is the heavy start really there? one short request in the home folder
        h = W.home("C")
        q = subprocess.run([CLAUDE, "-p", "Say ok.", "--model", "claude-haiku-5-5", "--strict-mcp-config", "--append-system-prompt-file", h + "/system.txt", "--output-format", "json"],
                           cwd=h, env=env("C", None, True), stdin=subprocess.DEVNULL, capture_output=True, text=True)
        r = json.loads(q.stdout)
        u = (r[-1] if isinstance(r, list) else r)["usage"]
        size = sum(u[k] for k in ("input_tokens", "cache_read_input_tokens", "cache_creation_input_tokens"))
        print("first request", size, flush=True)
        sys.exit(size < 90000)
    else:
        run(sys.argv[2], int(sys.argv[3]))
