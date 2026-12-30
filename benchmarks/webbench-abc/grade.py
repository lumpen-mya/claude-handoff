"""Web-Bench grading, shared by validate.py and run.py.

The agent never sees this side. A copy of its src/ is placed inside a grader checkout (tests, Playwright config, pinned
node_modules) and `playwright test` runs there on a port of its own. Each arm grades in its own clone of the project
folder, because vite keeps a cache in node_modules/.vite.
"""
import json
import os
import re
import shutil
import signal
import socket
import subprocess
import sys
import tempfile

BENCH = os.environ.get("BENCH_DIR", os.path.expanduser("~/agent/bench-work"))
UPSTREAM = os.path.join(BENCH, "upstream", "projects")
GRADER = os.path.join(BENCH, "grader")
MAC = sys.platform == "darwin"
NODE_PATH = (os.path.expanduser("~/exec-daemon") + ":/opt/homebrew/bin" if MAC else os.path.dirname(shutil.which("node") or "/usr/bin/node")) + ":/usr/bin:/bin:/usr/sbin:/sbin"
LANG = "en_US.UTF-8" if MAC else "C.UTF-8"
CP = ["cp", "-Rc"] if MAC else ["cp", "-a", "--reflink=auto"]
WORKERS = 3
DB = {"expressjs", "nextjs", "nosql", "sequelize"}  # need sqlite or mongodb


def tasks(project):
    """The project's own requests, task-1..task-20 (the `init` line is the starting state, src-init)."""
    with open(os.path.join(UPSTREAM, project, "tasks.jsonl")) as f:
        rows = [json.loads(x) for x in f if x.strip()]
    return [r for r in rows if r["id"] != "init"]


def candidates():
    """Projects with 20 requests that need no database (none of the rest needs Docker)."""
    ps = [p for p in sorted(os.listdir(UPSTREAM)) if os.path.exists(os.path.join(UPSTREAM, p, "tasks.jsonl"))]
    return [p for p in ps if p not in DB and len(tasks(p)) == 20]


def test_timeout(project):
    """ms per test: the project's own development value, at least 10 s, or Playwright's 30 s where it sets none. Upstream's
    production mode gives every test 30 s, and then one missing button costs a minute with the retry."""
    with open(os.path.join(UPSTREAM, project, "playwright.config.js")) as f:
        m = re.search(r"^  timeout: process\.env\.IS_EVAL_PRODUCTION \? [\d_]+ : ([\d_]+)", f.read(), re.M)
    return max(10_000, int(m[1])) if m else 30_000


def port_free(port):
    for fam, host in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
        with socket.socket(fam) as s:
            if s.connect_ex((host, port)) == 0:
                return False
    return True


def grader_dir(project, slot):
    """grader/<slot>/<project>: same depth as grader/projects/<project>, so pnpm's relative links keep working."""
    d = os.path.join(GRADER, slot, project)
    if not os.path.isdir(d):
        os.makedirs(os.path.dirname(d), exist_ok=True)
        subprocess.run([*CP, os.path.join(GRADER, "projects", project), d], check=True)
    return d


def grade(project, src, upto, slot, port, timeout=900):
    """Run init + task-1..upto on a copy of src. Returns per-spec results; `pass` is the spec of request `upto` alone."""
    d = grader_dir(project, slot)
    ev = os.path.join(d, "eval")
    shutil.rmtree(ev, ignore_errors=True)
    shutil.rmtree(os.path.join(d, "node_modules", ".vite"), ignore_errors=True)
    shutil.copytree(src, ev, symlinks=False, ignore_dangling_symlinks=True, ignore=shutil.ignore_patterns("node_modules", ".git"))
    assets = os.path.join(d, "assets")
    if os.path.isdir(assets) and not os.path.exists(os.path.join(ev, "assets")):
        shutil.copytree(assets, os.path.join(ev, "assets"))
    specs = [f"test/{n}.spec.js" for n in ["init"] + [f"task-{i}" for i in range(1, upto + 1)]]
    specs = [s for s in specs if os.path.exists(os.path.join(d, s))]
    if not port_free(port):
        return {"pass": None, "error": f"port {port} busy"}
    out = tempfile.NamedTemporaryFile(suffix=".json", delete=False).name
    env = {"HOME": os.path.expanduser("~"), "PATH": NODE_PATH, "LANG": LANG, "TMPDIR": tempfile.gettempdir(), "EVAL": "true",
           "EVAL_PROJECT_ROOT": ev, "EVAL_PROJECT_PORT": str(port), "EVAL_TASK": f"task-{upto}", "IS_EVAL_PRODUCTION": "true",
           "MAX_TEST_WORKERS": str(WORKERS), "PLAYWRIGHT_JSON_OUTPUT_NAME": out, "NG_CLI_ANALYTICS": "false", "NO_UPDATE_NOTIFIER": "1"}
    p = subprocess.Popen(["node_modules/.bin/playwright", "test", *specs, "--reporter=json", f"--workers={WORKERS}", "--retries=1", f"--timeout={test_timeout(project)}"],
                         cwd=d, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, start_new_session=True)
    try:
        log = p.communicate(timeout=timeout)[0]
    except subprocess.TimeoutExpired:
        log = "grading timeout"
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # playwright's web server, if anything is left of it
        except (ProcessLookupError, PermissionError):
            pass
    try:
        with open(out) as f:
            r = json.load(f)
    except ValueError:
        return {"pass": None, "error": log[-600:]}
    finally:
        os.unlink(out)
    res, flaky = {}, 0

    def walk(suite, file):
        nonlocal flaky
        for t in suite.get("specs", []):
            res[file] = res.get(file, True) and t["ok"]
            flaky += sum(x.get("status") == "flaky" for x in t["tests"])
        for s in suite.get("suites", []):
            walk(s, file)
    for s in r.get("suites", []):
        walk(s, os.path.basename(s["file"]).replace(".spec.js", ""))
    if not res:
        return {"pass": False, "all": False, "failed": ["(no test ran)"], "error": (json.dumps(r.get("errors"))[:600])}
    bad = sorted((k for k, v in res.items() if not v), key=lambda k: int(k.split("-")[1]) if "-" in k else 0)
    return {"pass": res.get(f"task-{upto}"), "all": not bad, "failed": bad, "specs": len(res), "flaky": flaky}
