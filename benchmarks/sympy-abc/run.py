"""Run SWE-bench sympy tasks with claude -p in three arms and store one row per run.

  A  no plugin      B  plugin, defaults      C  plugin + `tool-diet.py on`

  python3 run.py setup                      create the three isolated homes, install the plugin in B and C
  python3 run.py run <out.jsonl> <id>...    run tasks in order, at most 2 claude processes at a time

Isolation: the plugin keeps its state in ~/.claude/handoffs whatever CLAUDE_CONFIG_DIR says, so every arm gets
its own HOME as well, with CLAUDE_CONFIG_DIR=$HOME/.claude. The tool diet is keyed to the repository path, so the
work folder is deleted and rebuilt at the same path for every run (one path per arm), like one repository in daily use.
Login: read from TOKEN_FILE (or, without that file, CLAUDE_CODE_OAUTH_TOKEN of the caller) right before each claude -p
and passed only in that process's environment.
"""
import concurrent.futures as cf
import glob
import json
import os
import shutil
import subprocess
import sys
import threading
import time

sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import te
from grade import BENCH, PY_BIN, TASKS, git, grade, make_tree, test_files

ARMS = os.environ.get("BENCH_ARMS", "ABC")
MAC = sys.platform == "darwin"
MODEL = os.environ.get("BENCH_MODEL", "claude-sonnet-5-5")
TOKEN_FILE = os.path.expanduser("~/.bench-token")
SKILL = "plugins/save-my-tokens/skills/save-my-tokens/scripts/tool-diet.py"
TIMEOUT = 2400
PROMPT = """This folder is a checkout of the sympy library. Fix the issue below by changing the library's source code.

- `python` (3.9) with sympy's dependencies is on PATH. Run a test file with `python bin/test path/to/test_file.py`.
- Hidden tests will check the fix. Do not commit.

<issue>
{}
</issue>"""
lock = threading.Lock()


def home(arm):
    return os.path.join(BENCH, "homes", arm)


def env(arm, login=False):
    h = home(arm)
    e = {"HOME": h, "CLAUDE_CONFIG_DIR": h + "/.claude", "PATH": f"{PY_BIN}:{os.path.dirname(shutil.which('claude') or '') or '/usr/local/bin'}:/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin",
         "SHELL": "/bin/zsh" if MAC else "/bin/bash", "LANG": "en_US.UTF-8" if MAC else "C.UTF-8", "TERM": "dumb", "USER": "bench", "TMPDIR": h + "/tmp",
         "DISABLE_AUTOUPDATER": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    if MAC:
        e["CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"] = "1"
    else:  # on Linux that switch also puts Bash in a sandbox, which a default install does not have: drop the sign-in here
        e["BASH_ENV"] = h + "/bash_env"
    if arm == "T":
        e["TE_PYTHON"] = te.python(h)
    if login:
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE) as f:
                e["CLAUDE_CODE_OAUTH_TOKEN"] = f.read().strip()
        else:
            e["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
    return e


def diet(arm, *args):
    p = glob.glob(home(arm) + "/.claude/plugins/cache/*/save-my-tokens/*/skills/save-my-tokens/scripts/tool-diet.py")
    return subprocess.run(["/usr/bin/python3", "-I", p[0], *args], env=env(arm), check=True, capture_output=True, text=True).stdout


def setup():
    for arm in ARMS:
        os.makedirs(home(arm) + "/tmp", exist_ok=True)
        os.makedirs(home(arm) + "/.claude", exist_ok=True)
        with open(home(arm) + "/bash_env", "w") as f:
            f.write(te.BASH_ENV)
        if arm == "T":
            te.install(env(arm, True), home(arm))
        elif arm != "A":
            for c in (["marketplace", "add", os.environ.get("BENCH_SOURCE", "lumpen-mya/claude-handoff")], ["install", "save-my-tokens@claude-handoff"]):
                r = subprocess.run(["claude", "plugin", *c], env=env(arm), cwd=home(arm), capture_output=True, text=True)
                print(arm, r.returncode, (r.stdout + r.stderr).strip()[-300:])
        if arm == "C":
            print(diet("C", "on").strip())
            if os.environ.get("BENCH_AGENT") == "off":  # leave the Agent tool out as well (v0.7.5 and later; the default since v0.7.6)
                print(diet("C", "agent", "off").strip())
        print(arm, subprocess.run(["claude", "plugin", "list"], env=env(arm), cwd=home(arm), capture_output=True, text=True).stdout.strip())


def diet_state():
    fs = [f for f in glob.glob(home("C") + "/.claude/handoffs/tools/*.json")]
    return json.load(open(fs[0])) if fs else {"sessions": [], "added": []}


def one(task, arm, out):
    tid, tree = task["instance_id"], os.path.join(BENCH, "work", arm, "sympy")
    make_tree(task, tree)
    denied = []
    if arm == "C":
        denied = diet_state().get("added", [])
        if denied:  # the rebuilt folder lost .claude/settings.local.json: put the plugin's own deny list back
            diet("C", "--root", tree, "apply", os.path.join(tree, ".claude", "settings.local.json"))
        else:  # first task: leave the tools out from the start, as `seed` does for a new folder
            diet("C", "seed", tree)
        denied = json.load(open(os.path.join(tree, ".claude", "settings.local.json")))["permissions"]["deny"]
        with open(os.path.join(tree, ".git", "info", "exclude"), "a") as f:
            f.write("\n.claude/settings.local.json\n")
    if arm == "T":
        denied, spent = te.apply(env(arm), tree), te.overhead(home(arm))
    cmd = ["claude", "-p", PROMPT.format(task["problem_statement"]), "--output-format", "json", "--model", MODEL,
           "--strict-mcp-config", "--permission-mode", "acceptEdits",
           "--allowedTools", "Bash,Read,Edit,Write,Grep,Glob,Agent,Skill,TodoWrite,TaskCreate,TaskUpdate,TaskList,TaskGet"]
    t0, row = time.time(), {"task": tid, "arm": arm, "started": time.strftime("%Y-%m-%dT%H:%M:%S")}
    try:
        p = subprocess.run(cmd, cwd=tree, env=env(arm, True), stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=TIMEOUT)
        with open(os.path.join(BENCH, "raw", f"{tid}-{arm}-{int(t0)}.json"), "w") as f:
            f.write(p.stdout)
        r = json.loads(p.stdout)
        r = r[-1] if isinstance(r, list) else r
        mu = r.get("modelUsage") or {}
        s = lambda k: sum(m.get(k, 0) for m in mu.values())
        row.update(ok=p.returncode == 0 and not r.get("is_error"), error=None if not r.get("is_error") else r.get("subtype"),
                   input=s("inputTokens"), cache_write=s("cacheCreationInputTokens"), cache_read=s("cacheReadInputTokens"),
                   output=s("outputTokens"), cost=r.get("total_cost_usd"), turns=r.get("num_turns"), models=mu,
                   main_usage={k: v for k, v in (r.get("usage") or {}).items() if isinstance(v, int)},
                   cache_ttl=(r.get("usage") or {}).get("cache_creation"))
        if r.get("is_error") and (r.get("api_error_status") in (401, 403, 429) or "limit" in str(r.get("result")).lower()[:300]):
            row["error"] = "limit"  # stopped by the account, not by the task: run it again later
            row["api_status"] = r.get("api_error_status")
    except subprocess.TimeoutExpired:
        row.update(ok=False, error="timeout")
    except ValueError:
        row.update(ok=False, error=f"no json, exit {p.returncode}")
    row["secs"] = round(time.time() - t0, 1)
    if arm in "CT":
        row["denied"] = denied
    if arm == "T":
        te.settle(home(arm))
        row["overhead"] = {k: round(v - spent[k], 1) for k, v in te.overhead(home(arm)).items()}
    git(tree, "add", "-A", "--", ".", ":(exclude).claude")
    patch = git(tree, "diff", "--cached", "--binary", "HEAD", "--", ".", *[f":(exclude){f}" for f in test_files(task)])
    row["patch_lines"] = sum(1 for x in patch.splitlines() if x[:1] in (b"+", b"-") and x[:3] not in (b"+++", b"---"))
    try:
        row["grade"] = grade(task, patch)
    except subprocess.CalledProcessError as e:
        row["grade"] = {"resolved": False, "error": "patch did not apply" if "apply" in e.cmd else str(e.cmd[:4])}
    with lock, open(out, "a") as f:
        f.write(json.dumps(row) + "\n")
    print(tid, arm, "ok" if row["ok"] else row["error"], "resolved" if row["grade"]["resolved"] else "not resolved",
          row.get("cost"), row["secs"], flush=True)
    return row


def run(out, ids):
    if not os.path.exists(TOKEN_FILE) and not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        sys.exit("no sign-in: token file and CLAUDE_CODE_OAUTH_TOKEN are missing")
    os.makedirs(os.path.join(BENCH, "raw"), exist_ok=True)
    # a run that never produced tokens (login, usage limit) is not done; every other row, failures included, is kept
    done = {(r["task"], r["arm"]) for r in map(json.loads, open(out)) if r["error"] != "limit" and (r.get("output") or r["error"] == "timeout")} if os.path.exists(out) else set()
    for i, tid in enumerate(ids):  # one task at a time; the arm order rotates; each arm runs its tasks in the same order
        arms = [a for a in ARMS[i % len(ARMS):] + ARMS[:i % len(ARMS)] if (tid, a) not in done]
        with cf.ThreadPoolExecutor(len(ARMS)) as ex:
            rows = list(ex.map(lambda a: one(TASKS[tid], a, out), arms))
        if any(r["error"] == "limit" or (not r.get("output") and r["error"] != "timeout") for r in rows):
            sys.exit("a run produced no tokens (login or usage limit?): stopping")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else run(sys.argv[2], sys.argv[3:])
