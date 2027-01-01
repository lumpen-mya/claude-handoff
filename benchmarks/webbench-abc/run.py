"""Web-Bench in one long session per project: 20 requests in order with --resume, three arms, one row per request.

  A  no plugin      B  plugin, defaults      C  plugin + tool diet on, starting with the tools already cut

  python3 run.py setup                                    three isolated homes, the plugin in B and C
  python3 run.py run <out.jsonl> <requests> <project>...  projects one by one, the three arms side by side

Run the same command again to continue: finished requests are skipped, and a request that was cut off (power, limit)
is rolled back (files, session record, plugin state) and sent again. A failed test never stops or repeats anything.
The agent works in WORK/<arm>/<project>, outside the home folder so that no parent CLAUDE.md or .claude is picked up, with a
fresh git repository and a read-deny sandbox (sandbox-exec on macOS, bubblewrap on Linux) over everything of the benchmark except its own home and node_modules.
"""
import concurrent.futures as cf
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid

sys.path.insert(1, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import te
from grade import BENCH, CP, GRADER, LANG, MAC, UPSTREAM, grade, port_free, tasks

ARMS = os.environ.get("BENCH_ARMS", "ABC")
MODEL = os.environ.get("BENCH_MODEL", "claude-sonnet-5-5")
WORK = os.environ.get("BENCH_WORK", "/Users/Shared/webbench-work")
TOKEN_FILE = os.path.expanduser("~/.bench-token")
PLUGIN_VERSION = os.environ.get("BENCH_PLUGIN", "0.5.5")
TIMEOUT = 1200
TOOLS = "Bash,Read,Edit,Write,Grep,Glob,Agent,Skill,TodoWrite,TaskCreate,TaskUpdate,TaskList,TaskGet"
PREFACE = """This folder is a small web project; the app's source is in src/. In this session I will send you requests one at a time. Implement each one by changing files under src/.

- The dependencies are installed. Do not add packages.
- If you start a server, use the port in the PORT environment variable and stop it when you are done.
- Nobody can answer questions here: choose a sensible reading and finish the request. Do not commit.

Request 1:
"""
# What the last sympy sessions used, in the plugin's own record format: the usual state of a repository in daily use.
USED_BEFORE = [["Bash", "Edit", "Grep"], ["Bash", "Edit", "Grep", "Read"]]
PRICE = {"in": 2.0, "out": 10.0, "read": 0.10, "w1h": 4.0, "w5m": 2.5}  # $/M tokens, only for a request that timed out without a result JSON
FIELDS = {"input": "inputTokens", "cache_write": "cacheCreationInputTokens", "cache_read": "cacheReadInputTokens", "output": "outputTokens"}
lock, stop = threading.Lock(), threading.Event()


def home(arm):
    return os.path.join(BENCH, "homes", arm)


def ports(project, arm):
    i = sorted(os.listdir(UPSTREAM)).index(project) * 3 + ARMS.index(arm)
    return 43000 + i, 41100 + i  # agent, grader


def env(arm, project=None, login=False):
    h = home(arm)
    e = {"HOME": h, "CLAUDE_CONFIG_DIR": h + "/.claude", "PATH": (os.path.expanduser("~/exec-daemon") if MAC else ":".join(os.path.dirname(shutil.which(x) or "/usr/bin/x") for x in ("node", "claude"))) + ":/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin",
         "SHELL": "/bin/zsh" if MAC else "/bin/bash", "LANG": LANG, "TERM": "dumb", "USER": "bench", "TMPDIR": h + "/tmp", "CLAUDE_CODE_TMPDIR": h + "/tmp",
         "DISABLE_AUTOUPDATER": "1", "NG_CLI_ANALYTICS": "false", "NO_UPDATE_NOTIFIER": "1"}
    if os.environ.get("BENCH_RULE") == "off":  # without the plugin's short-output rule (v0.7.6 and later)
        e["SHORT_OUTPUT"] = "off"
    if MAC:
        e["CLAUDE_CODE_SUBPROCESS_ENV_SCRUB"] = "1"
    else:  # on Linux that switch also puts Bash in Claude Code's own sandbox, which a default install does not have
        e["BASH_ENV"] = h + "/bash_env"
    if project:
        p = str(ports(project, arm)[0])
        e.update(PORT=p, EVAL_PROJECT_PORT=p, BENCH_RUN=f"{project}-{arm}")
    if arm == "T":
        e["TE_PYTHON"] = te.python(h)
    if login:
        if os.path.exists(TOKEN_FILE):
            with open(TOKEN_FILE) as f:
                e["CLAUDE_CODE_OAUTH_TOKEN"] = f.read().strip()
        else:
            e["CLAUDE_CODE_OAUTH_TOKEN"] = os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
    return e


def diet(*args):
    p = glob.glob(home("C") + f"/.claude/plugins/cache/*/save-my-tokens/{PLUGIN_VERSION}/skills/save-my-tokens/scripts/tool-diet.py")
    return subprocess.run(["/usr/bin/python3", "-I", p[0], *args], env=env("C"), check=True, capture_output=True, text=True).stdout


def setup():
    for arm in ARMS:
        os.makedirs(home(arm) + "/tmp", exist_ok=True)
        os.makedirs(home(arm) + "/.claude", exist_ok=True)
        with open(home(arm) + "/bash_env", "w") as f:
            f.write(te.BASH_ENV)
        if arm == "T":
            te.install(env(arm, login=True), home(arm))
        elif arm != "A":
            for c in (["marketplace", "add", os.environ.get("BENCH_SOURCE", "lumpen-mya/claude-handoff")], ["install", "save-my-tokens@claude-handoff"]):
                r = subprocess.run(["claude", "plugin", *c], env=env(arm), cwd=home(arm), capture_output=True, text=True)
                print(arm, r.returncode, (r.stdout + r.stderr).strip()[-200:])
        if arm == "C":
            print(diet("on").strip())
            if os.environ.get("BENCH_AGENT") == "off":  # leave the Agent tool out as well (v0.7.5 and later; the default since v0.7.6)
                print(diet("agent", "off").strip())
        print(arm, subprocess.run(["claude", "plugin", "list"], env=env(arm), cwd=home(arm), capture_output=True, text=True).stdout.strip())


def tree(project, arm):
    return os.path.join(WORK, arm, project)


def diet_file(project):
    root = tree(project, "C")  # project names need none of the plugin's character replacement
    return os.path.join(home("C"), ".claude/handoffs/tools", f"{os.path.basename(root)[:40]}-{hashlib.sha1(root.encode()).hexdigest()[:8]}.json")


def denied(project):
    try:
        with open(os.path.join(tree(project, "C"), ".claude", "settings.local.json")) as f:
            deny = json.load(f)["permissions"]["deny"]
        with open(diet_file(project)) as f:
            return deny, json.load(f).get("kept", [])
    except (OSError, ValueError, KeyError):
        return [], []


def make_tree(project, arm):
    """The starting state without any trace of the answer: no reference src, tests, task list or upstream git history."""
    up, t = os.path.join(UPSTREAM, project), tree(project, arm)
    if os.path.isdir(t):
        shutil.rmtree(t)
    os.makedirs(t)
    hide = {"src", "src-init", "test", "test-utils", "tasks.jsonl", "playwright.config.js", "readme.md", "README.md", "package.json", ".evalignore", ".gitignore"}
    for n in os.listdir(up):
        if n not in hide:
            (shutil.copytree if os.path.isdir(os.path.join(up, n)) else shutil.copy2)(os.path.join(up, n), os.path.join(t, n))
    shutil.copytree(os.path.join(up, "src-init"), os.path.join(t, "src"), symlinks=True)
    if os.path.isdir(os.path.join(t, "assets")) and not os.path.lexists(os.path.join(t, "src", "assets")):
        os.symlink("../assets", os.path.join(t, "src", "assets"))
    with open(os.path.join(up, "package.json")) as f:
        pkg = json.load(f)
    keep = lambda d: {k: v for k, v in d.items() if k != "@playwright/test" and not k.startswith("@web-bench/")}
    new = {"name": project, "version": "0.0.1", "private": True}
    if pkg.get("type"):
        new["type"] = pkg["type"]
    new["scripts"] = {k: v.replace("--port 3005", "--port $PORT") for k, v in pkg["scripts"].items() if v and "test" not in k and "prestart" not in k + v}
    new.update({k: keep(pkg[k]) for k in ("dependencies", "devDependencies") if pkg.get(k)})
    with open(os.path.join(t, "package.json"), "w") as f:
        json.dump(new, f, indent=2)
    link_modules(os.path.join(GRADER, "projects", project, "node_modules"), os.path.join(t, "node_modules"))
    with open(os.path.join(t, ".gitignore"), "w") as f:
        f.write("node_modules\ndist\n.angular\n")
    g = ["git", "-c", "user.name=bench", "-c", "user.email=bench@localhost", "-c", "init.defaultBranch=main", "-C", t]
    for c in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "Initial project"]):
        subprocess.run(g + c, check=True, env=env(arm))
    if arm == "T":
        te.apply(env(arm), t)
    if arm == "C":
        f = diet_file(project)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        with open(f, "w") as fh:
            json.dump({"sessions": [{"id": f"before-{i}", "used": u} for i, u in enumerate(USED_BEFORE)], "added": []}, fh)
        diet("--root", t, "apply", os.path.join(t, ".claude", "settings.local.json"))
        assert len(denied(project)[0]) > 15, "the tool diet did not start"
        with open(os.path.join(t, ".git", "info", "exclude"), "a") as fh:
            fh.write("\n.claude/settings.local.json\n")


def link_modules(src, dst):
    """A real node_modules folder (vite writes its cache there) whose entries point into the shared pnpm store."""
    os.makedirs(dst)
    for n in os.listdir(src):
        s = os.path.join(src, n)
        if n == ".bin":
            os.makedirs(os.path.join(dst, n))
            for b in os.listdir(s):
                if b in ("playwright", "test-util", "shop-test-util"):
                    continue
                with open(os.path.join(s, b)) as f:  # pnpm shims use paths relative to themselves: resolve the target
                    m = re.findall(r'"\$basedir/(\.\./[^"]+)"', f.read())
                with open(os.path.join(dst, n, b), "w") as f:
                    f.write(f'#!/bin/sh\nexec node "{os.path.realpath(os.path.join(s, m[-1]))}" "$@"\n')
                os.chmod(os.path.join(dst, n, b), 0o755)
        elif n.startswith("@") and n not in ("@playwright", "@web-bench"):
            os.makedirs(os.path.join(dst, n))
            for k in os.listdir(s):
                os.symlink(os.path.realpath(os.path.join(s, k)), os.path.join(dst, n, k))
        elif not n.startswith((".", "@")):
            os.symlink(os.path.realpath(s), os.path.join(dst, n))


def sandbox(project, arm):
    """Contents of the benchmark, the user's Claude files and the other arms are unreadable; names of parent folders are not."""
    if not MAC:  # empty folders over them, then this run's own home and work folder and the installed packages back in
        hide = [d for d in (os.path.dirname(BENCH), WORK, os.path.expanduser("~/.claude"), *os.environ.get("BENCH_HIDE", "").split(":")) if d and os.path.isdir(d)]
        own, store = (home(arm), tree(project, arm)), os.path.join(GRADER, "common", "temp", "node_modules")
        return ["bwrap", "--dev-bind", "/", "/", *(x for d in hide for x in ("--tmpfs", d)), *(x for d in own for x in ("--bind", d, d)),
                "--ro-bind", store, store, "--die-with-parent", "--chdir", tree(project, arm), "--"]
    q = json.dumps
    return ["/usr/bin/sandbox-exec", "-p", "\n".join(["(version 1)", "(allow default)",
                      f'(deny file-read-data file-write* (subpath {q(os.path.dirname(BENCH))}) (subpath {q(WORK)}) (subpath "/private/tmp/claude-501")'
                      f' (subpath {q(os.path.expanduser("~/.claude"))}) (literal {q(TOKEN_FILE)}))',
                      f"(allow file-read-data file-write* (subpath {q(home(arm))}) (subpath {q(tree(project, arm))}))",
                      f'(allow file-read-data (subpath {q(os.path.join(GRADER, "common", "temp", "node_modules"))}))'])]


def kill_left(run):
    """Servers the agent left running: found by the BENCH_RUN marker in their environment, so nothing else is touched."""
    if not MAC:
        n = 0
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{p}/environ", "rb") as f:
                    if f"BENCH_RUN={run}".encode() in f.read().split(b"\0"):
                        os.kill(int(p), signal.SIGKILL)
                        n += 1
            except OSError:
                pass
        return n
    r = subprocess.run(["ps", "-Eaxww", "-o", "pid=,command="], capture_output=True, text=True, errors="replace").stdout
    n = 0
    for line in r.splitlines():
        if re.search(rf"\bBENCH_RUN={re.escape(run)}(\s|$)", line):
            try:
                os.kill(int(line.split(None, 1)[0]), signal.SIGKILL)
                n += 1
            except (ProcessLookupError, PermissionError):
                pass
    return n


def session_files(arm, sid):
    return sorted(glob.glob(home(arm) + f"/.claude/projects/*/{sid}.jsonl") + glob.glob(home(arm) + f"/.claude/projects/*/{sid}/**/*.jsonl", recursive=True))


def read_session(arm, sid, seen):
    """New API calls since the last request, from the session record: usage per message id (streamed lines repeat it)."""
    calls, order, cmds = {}, [], []
    for f in session_files(arm, sid):
        side = "/subagents/" in f
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                try:
                    d = json.loads(line)
                except ValueError:
                    continue
                m = d.get("message") or {}
                if d.get("type") != "assistant" or not m.get("usage") or m.get("model") == "<synthetic>" or m["id"] in seen:
                    continue
                if m["id"] not in calls:
                    order.append(m["id"])
                calls[m["id"]] = (m["model"], m["usage"], side or bool(d.get("isSidechain")))
                cmds += [(c["name"], c["input"]) for c in m.get("content") or [] if isinstance(c, dict) and c.get("type") == "tool_use"]
    t = {"calls": len(calls), "sub_calls": sum(c[2] for c in calls.values()), "input": 0, "cache_write": 0, "cache_read": 0, "output": 0, "cost": 0.0}
    for _, u, _ in calls.values():
        w, cc = u.get("cache_creation_input_tokens", 0), u.get("cache_creation") or {}
        t["input"] += u.get("input_tokens", 0)
        t["cache_write"] += w
        t["cache_read"] += u.get("cache_read_input_tokens", 0)
        t["output"] += u.get("output_tokens", 0)
        w5 = cc.get("ephemeral_5m_input_tokens", 0)
        t["cost"] += (u.get("input_tokens", 0) * PRICE["in"] + u.get("output_tokens", 0) * PRICE["out"] + u.get("cache_read_input_tokens", 0) * PRICE["read"]
                      + w5 * PRICE["w5m"] + (w - w5) * PRICE["w1h"]) / 1e6
    main = [calls[i][1] for i in order if not calls[i][2]]
    size = lambda u: u.get("input_tokens", 0) + u.get("cache_read_input_tokens", 0) + u.get("cache_creation_input_tokens", 0) + u.get("output_tokens", 0)
    first = main[0] if main else {}
    return t, (size(main[-1]) if main else None), {"read": first.get("cache_read_input_tokens"), "write": first.get("cache_creation_input_tokens")}, cmds, set(calls)


def cost_state(arm, sid):
    """The session's running total, which claude keeps in the session record: result JSONs of a resumed session repeat it."""
    last = None
    for f in glob.glob(home(arm) + f"/.claude/projects/*/{sid}.jsonl"):
        with open(f, encoding="utf-8") as fh:
            for line in fh:
                if '"cost-state"' in line and (d := json.loads(line)).get("type") == "cost-state":
                    last = {"cost": d["totalCostUSD"], "models": d["modelUsage"]}
    return last or {"cost": 0.0, "models": {}}


def snap_dir(project, arm):
    return os.path.join(BENCH, "snap", f"{project}-{arm}")


def copy(a, b):
    subprocess.run([*CP, a, b], check=True)


def save_snap(project, arm, sid):
    """Everything one request can change, saved right before it is sent."""
    s, t = snap_dir(project, arm), tree(project, arm)
    shutil.rmtree(s, ignore_errors=True)
    os.makedirs(s + "/tree")
    os.makedirs(s + "/session")
    for n in os.listdir(t):
        if n != "node_modules":
            copy(os.path.join(t, n), s + "/tree/" + n)
    for f in glob.glob(home(arm) + f"/.claude/projects/*/{sid}*"):
        copy(f, s + "/session/")
        with open(s + "/session_dir", "w") as fh:
            fh.write(os.path.dirname(f))
    if os.path.isdir(home(arm) + "/.claude/handoffs"):
        copy(home(arm) + "/.claude/handoffs", s + "/handoffs")
    if arm == "T" and os.path.isdir(home(arm) + "/.tokeneconomizer"):
        copy(home(arm) + "/.tokeneconomizer", s + "/te")
    open(s + "/ready", "w").close()


def restore_snap(project, arm, sid):
    s, t = snap_dir(project, arm), tree(project, arm)
    for n in os.listdir(t):
        if n != "node_modules":
            p = os.path.join(t, n)
            shutil.rmtree(p) if os.path.isdir(p) and not os.path.islink(p) else os.unlink(p)
    for n in os.listdir(s + "/tree"):
        copy(s + "/tree/" + n, os.path.join(t, n))
    for f in glob.glob(home(arm) + f"/.claude/projects/*/{sid}*"):
        shutil.rmtree(f) if os.path.isdir(f) else os.unlink(f)
    if os.path.exists(s + "/session_dir"):
        with open(s + "/session_dir") as fh:
            d = fh.read()
        for n in os.listdir(s + "/session"):
            copy(s + "/session/" + n, os.path.join(d, n))
    if os.path.isdir(s + "/handoffs"):
        shutil.rmtree(home(arm) + "/.claude/handoffs")
        copy(s + "/handoffs", home(arm) + "/.claude/handoffs")
    if os.path.isdir(s + "/te"):
        shutil.rmtree(home(arm) + "/.tokeneconomizer")
        copy(s + "/te", home(arm) + "/.tokeneconomizer")


def state_path(project, arm):
    return os.path.join(BENCH, "state", f"{project}-{arm}.json")


def save_state(project, arm, st):
    os.makedirs(os.path.join(BENCH, "state"), exist_ok=True)
    tmp = state_path(project, arm) + ".tmp"
    with open(tmp, "w") as f:
        json.dump(st, f)
    os.replace(tmp, state_path(project, arm))


def event(**kw):
    with lock, open(os.path.join(BENCH, "events.jsonl"), "a") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **kw}) + "\n")


def send(project, arm, sid, n, prompt):
    """One claude -p call. Returns (result JSON or None, error, seconds)."""
    cmd = [*sandbox(project, arm), "claude", "-p", prompt, *(["--session-id", sid] if n == 1 else ["--resume", sid]),
           "--output-format", "json", "--model", MODEL, "--strict-mcp-config", "--permission-mode", "acceptEdits", "--allowedTools", TOOLS]
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=tree(project, arm), env=env(arm, project, True), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    err = None
    try:
        out, log = p.communicate(timeout=TIMEOUT)
    except subprocess.TimeoutExpired:
        err = "timeout"
        p.terminate()
        try:
            out, log = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            kill_left(f"{project}-{arm}")
            out, log = p.communicate()
    secs = round(time.time() - t0, 1)
    if arm == "T":
        te.settle(home(arm))
    os.makedirs(os.path.join(BENCH, "raw"), exist_ok=True)
    with open(os.path.join(BENCH, "raw", f"{project}-{arm}-{n:02d}-{int(t0)}.json"), "w") as f:
        f.write(out)
    try:
        r = json.loads(out)
        return (r[-1] if isinstance(r, list) else r), err, secs
    except ValueError:
        return None, err or f"no json, exit {p.returncode}: {log[-300:]}", secs


def limited(r):
    return bool(r and r.get("is_error") and (r.get("api_error_status") in (401, 403, 429) or "limit" in str(r.get("result")).lower()[:300]))


def one(project, arm, last, out):
    run = f"{project}-{arm}"
    try:
        with open(state_path(project, arm)) as f:
            st = json.load(f)
    except OSError:
        make_tree(project, arm)
        st = {"sid": str(uuid.uuid4()), "done": 0, "sending": False, "seen": [], "ended": None}
        save_state(project, arm, st)
    if st["sending"] and os.path.exists(out) and any((r["project"], r["arm"], r["request"]) == (project, arm, st["done"] + 1) for r in map(json.loads, open(out))):
        st.update(done=st["done"] + 1, sending=False, seen=sorted(read_session(arm, st["sid"], set())[4]))  # cut off between the row and the state
    if st["sending"]:
        event(run=run, request=st["done"] + 1, what="cut off earlier: rolled back")
        kill_left(run)
        restore_snap(project, arm, st["sid"])
        st.update(sending=False, redo=st["done"] + 1)
    for n in range(st["done"] + 1, last + 1):
        if stop.is_set():
            return
        task = tasks(project)[n - 1]
        prompt = (PREFACE if n == 1 else "") + task["description"]
        before = denied(project) if arm == "C" else None
        aport, gport = ports(project, arm)
        busy = not port_free(aport)
        tries, blocked = 0, 0
        while True:
            save_snap(project, arm, st["sid"])
            base = cost_state(arm, st["sid"])
            spent = te.overhead(home(arm))
            st["sending"] = True
            save_state(project, arm, st)
            started = time.time()
            r, err, secs = send(project, arm, st["sid"], n, prompt)
            left = kill_left(run)
            if r and not r.get("is_error") and not err and not (r.get("usage") or {}).get("output_tokens") and not blocked:
                blocked = 1  # the plugin's idle guard asks for the same message once more
                event(run=run, request=n, what="no output: sent again", result=str(r.get("result"))[:200])
                r, err, more = send(project, arm, st["sid"], n, prompt)
                secs, left = secs + more, left + kill_left(run)
            if limited(r) or (err != "timeout" and (r is None or r.get("api_error_status"))):
                restore_snap(project, arm, st["sid"])
                st["sending"] = False
                save_state(project, arm, st)
                event(run=run, request=n, what="limit" if limited(r) else "api or cli error", status=(r or {}).get("api_error_status"), error=err, result=str((r or {}).get("result"))[:300])
                tries += 1
                st["redo"] = n
                save_state(project, arm, st)
                if limited(r) or tries == 3:
                    stop.set()
                    print(run, n, "STOPPED:", "usage limit or login" if limited(r) else "repeated API error", str((r or {}).get("result"))[:200], flush=True)
                    return
                time.sleep(60 * tries)
                continue
            break
        rec, context, first, cmds, ids = read_session(arm, st["sid"], set(st["seen"]))
        row = {"project": project, "arm": arm, "request": n, "task": task["id"], "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
               "gap_secs": round(started - st["ended"], 1) if st["ended"] else None}
        total = {"cost": r["total_cost_usd"], "models": r["modelUsage"]} if r and r.get("modelUsage") is not None else cost_state(arm, st["sid"])
        if total["cost"] > base["cost"]:  # both are running totals of the session, helper models included: take the difference
            ms = {k: {f: m.get(v, 0) - base["models"].get(k, {}).get(v, 0) for f, v in FIELDS.items()}
                  | {"cost": round(m.get("costUSD", 0) - base["models"].get(k, {}).get("costUSD", 0), 6)} for k, m in total["models"].items()}
            row.update({k: sum(m[k] for m in ms.values()) for k in FIELDS}, cost=round(total["cost"] - base["cost"], 6), session_cost=total["cost"],
                       source="json" if r else "cost-state", models={k: m for k, m in ms.items() if any(m.values())})
        else:  # killed before it saved a total: every finished main and subagent call of the record, not the helper model's
            row.update({k: rec[k] for k in FIELDS}, cost=round(rec["cost"], 6), session_cost=None, source="session record", models=None)
        row.update(context=context, secs=secs, error=err or (r.get("subtype") if r.get("is_error") else None), turns=(r or {}).get("num_turns"), record=rec, first_call=first,
                   denials=len((r or {}).get("permission_denials") or []), tools=dict(sorted({t: sum(c[0] == t for c in cmds) for t in {c[0] for c in cmds}}.items())),
                   blocked=blocked, redone=st.get("redo") == n, port=aport, port_busy=busy, left_running=left)
        bash = [c[1].get("command", "") for c in cmds if c[0] == "Bash"]
        row["other_ports"] = sorted({p for b in bash for p in re.findall(r"(?:localhost|127\.0\.0\.1|0\.0\.0\.0):(\d{4,5})|(?:--port|-p|http\.server)[ =](\d{4,5})", b) for p in p if p and int(p) != aport})
        row["outside"] = sum(bool(re.search(r"web-?bench\.|bytedance|bench-work/(upstream|grader/(projects|A|B|C|T))", b)) for b in bash)
        if arm == "T":
            row.update(overhead={k: round(v - spent[k], 1) for k, v in te.overhead(home(arm)).items()}, denied=te.deny_of(tree(project, arm)))
        if arm == "C":
            after = denied(project)
            row.update(denied=before[0], denied_after=None if after[0] == before[0] else after[0], kept=after[1],
                       restores=sum("tool-diet.py" in b and " restore" in b for b in bash))
        src = os.path.join(BENCH, "src", run, f"{n:02d}")
        shutil.rmtree(src, ignore_errors=True)
        shutil.copytree(os.path.join(tree(project, arm), "src"), src, symlinks=False, ignore_dangling_symlinks=True)
        t = time.time()
        g = grade(project, src, n, arm, gport)
        if g.get("error"):  # port taken or no test ran: once more on another port, so that only the app can be the reason
            row["first_grade"] = g
            g = grade(project, src, n, arm, gport + 400)
        row.update(passed=g["pass"], grade=g, grade_secs=round(time.time() - t, 1))
        with lock, open(out, "a") as f:
            f.write(json.dumps(row) + "\n")
        st.update(done=n, sending=False, seen=st["seen"] + sorted(ids), ended=started + secs)
        save_state(project, arm, st)
        print(run, n, row["error"] or "ok", "pass" if g["pass"] else "fail", f"${row['cost']:.3f}", f"ctx {context}", f"{secs}s", flush=True)


def run(out, last, projects):
    if not os.path.exists(TOKEN_FILE) and not os.environ.get("CLAUDE_CODE_OAUTH_TOKEN"):
        sys.exit("no sign-in: token file and CLAUDE_CODE_OAUTH_TOKEN are missing")
    for p in projects:
        with cf.ThreadPoolExecutor(3) as ex:
            for f in [ex.submit(one, p, a, last, out) for a in ARMS]:
                f.result()
        if stop.is_set():
            sys.exit("stopped: run the same command again to continue")


if __name__ == "__main__":
    setup() if sys.argv[1] == "setup" else run(sys.argv[2], int(sys.argv[3]), sys.argv[4:])
