"""At what context size does a handoff pay? Long chains of Web-Bench projects in one conversation, forked at each size.

  python3 run.py setup <config.json>     one isolated home per chain, plugin + tool diet on (arm C of ../webbench-abc)
  python3 run.py run <config.json>       runs, and continues where it stopped

One chain = one folder with a subfolder per project, requests in a fixed order. Arm N is the trunk: it just goes on. When N's
context passes an arm's limit at the end of a request, the conversation (--fork-session) and all files are copied and that arm
goes its own way: H* writes a handoff note and starts a new session from it, K* runs /compact; both again whenever they
pass the limit. W<n> only gets `autoCompactWindow` n thousand in its settings and goes on: Claude Code compacts by itself. Everything before the fork is run once and belongs to every arm.

A conversation holds absolute paths and its cache depends on them, so all arms of a chain use the same live folder and home,
one at a time; the others are parked in BENCH. Chains run side by side. Grading runs behind, on copies.
"""
import concurrent.futures as cf
import hashlib
import json
import os
import queue
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "webbench-abc"))
import run as W  # noqa: E402  the harness of the A/B/C run
from grade import BENCH, UPSTREAM, GRADER, grade, port_free, tasks  # noqa: E402

CFG = json.load(open(sys.argv[2])) if len(sys.argv) > 2 else {}
NAME, CHAINS, LIMITS = CFG.get("name"), CFG.get("chains", {}), CFG.get("limits", {})
ROOT = os.path.join(BENCH, "threshold", str(NAME))
LIVE = f"/Users/Shared/smallapps/{NAME}"
OUT, GRADES = (os.path.join(HERE, "results", f"{NAME}{s}.jsonl") for s in ("", "_grades"))
CUT = os.path.join(HERE, "results", f"{NAME}_cut.json")  # chain -> last request, where trim() shortened it
BUDGET = CFG.get("budget", 78.5)  # a config with its own budget counts only its own rows and is never shortened. USD at list price over every run in results/, below the agreed 80 because three chains can be mid-step
FIT = 78.0  # trim() keeps the expected total below this
GRADERS = 3
lock, stop = threading.Lock(), threading.Event()
jobs = queue.Queue()
trimming, steps = threading.Lock(), [0]

PREFACE = """This folder holds several small web projects, one per subfolder; each app's source is in its src/. In this session I will send you requests one at a time, each starting with the project it is for. Implement it by changing files under that project's src/.

- The dependencies are installed. Do not add packages.
- If you start a server, use the port in the PORT environment variable and stop it when you are done.
- Nobody can answer questions here: choose a sensible reading and finish the request. Do not commit.

"""
NOTE = ("/save-my-tokens:save-my-tokens hand this off. The last request is finished and the context is large: write the handoff note to handoff.md in this "
        "folder, in the skill's format. A fresh session will read it and continue with my next request. Do not start anything else.")
START = "Read `handoff.md` and continue. My next request comes in the next message; for now just say you are ready."
# What context-size-guard.sh tells the model at its limit, in English.
ASK = ("The last request is finished and the context is large, so I will compact now. Reply with one copy-ready line in a code block: /compact <what must survive>. "
       "Only what must stay alive after compaction, comma-separated: pending results and remaining work, decisions to keep, open questions. No finished work, no narration.")


def home(chain):
    return os.path.join(ROOT, "homes", chain)


def tree(chain):
    return os.path.join(LIVE, chain)


W.home = home  # session_files, read_session and cost_state look below home(<chain>)
if not W.MAC:
    LIVE = os.path.join(W.WORK, "smallapps", str(NAME))
    W.tree = lambda project, chain: tree(chain)  # for W.sandbox


def reqs(chain):
    return [(p, k, t) for p in CHAINS[chain] for k, t in enumerate(tasks(p), 1)][:CFG.get("requests")]


def last_req(chain):
    n = len(reqs(chain))
    return min(n, json.load(open(CUT)).get(chain, n)) if os.path.exists(CUT) else n


def expected(ends):
    """Expected total of the run if every chain ends at ends[chain], known once N is complete. Arms are modelled on N's calls, output and
    context growth per request; one common factor, all arms together, corrects the model by what the arms really cost so far."""
    rs, rd, left, real, model, done = rows(OUT), 0.10e-6, 0.0, 0.0, 0.0, 0
    for c in CHAINS:
        n = {r["request"]: r for r in rs if r["chain"] == c and r["arm"] == "N"}
        for x, limit in LIMITS.items():
            own = [r for r in rs if r["chain"] == c and r["arm"] == x]
            if not own:
                continue
            at, ctx, fork = max([r["request"] for r in own if r["kind"] == "request"], default=own[0]["request"]), 16000, own[0]["request"]
            real += sum(r["cost"] for r in own)
            done += at - fork
            model += 0.13 + 3 * rd * limit
            for k in range(fork + 1, max(at, ends[c]) + 1):
                if k not in n:
                    continue
                y = n[k]["cost"] - n[k]["cache_read"] * rd + n[k]["record"]["calls"] * rd * ctx
                ctx += max(0, n[k]["context"] - n[k - 1]["context"])
                if ctx > limit and k < ends[c]:
                    y, ctx = y + 0.095 + 3 * rd * ctx, 16000
                if k <= at:
                    model += y
                else:
                    left += y
    return spent() + left * (real / model if done >= 60 else 1)


def trim():
    """If the total will pass FIT, shorten chains from the end, the same requests in every arm. Looks at the total only."""
    if "budget" in CFG:
        return
    ends, before = {c: last_req(c) for c in CHAINS}, None
    rs = rows(OUT)
    ctx = {(r["chain"], r["request"]): r["context"] for r in rs if r["arm"] == "N" and r["kind"] == "request"}
    if any((c, ends[c]) not in ctx for c in CHAINS):
        return  # N comes first and is not complete yet
    before = now = expected(ends)
    old = dict(ends)
    while now > FIT:
        # five requests off the chain that still ends with the largest context, among those where that saves anything
        for c in sorted(CHAINS, key=lambda c: -ctx[c, ends[c]]):
            t = expected({**ends, c: ends[c] - 5})
            if t < now - 0.01 and ends[c] > 65:
                ends[c], now = ends[c] - 5, t
                break
        else:
            break
    if ends != old:
        with open(CUT + ".tmp", "w") as f:
            json.dump(ends, f)
        os.replace(CUT + ".tmp", CUT)
        event(what="chains shortened to stay in the budget", ends=ends, expected_before=round(before, 2), expected_after=round(now, 2))
        print("TRIM", ends, f"expected total ${before:.2f} -> ${now:.2f}", flush=True)


def ports(chain):
    return 44000 + sorted(CHAINS).index(chain) + (50 if NAME != "main" else 0)


def env(chain, login=False):
    e = W.env(chain, None, login)
    p = str(ports(chain))
    # The plugin's own size notice is off in every arm; its compaction setting too (setup() writes the file that says so).
    e.update(PORT=p, EVAL_PROJECT_PORT=p, BENCH_RUN=f"thr-{NAME}-{chain}", CONTEXT_GUARD="off")
    return e


def event(**kw):
    with lock, open(os.path.join(ROOT, "events.jsonl"), "a") as f:
        f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), **kw}, ensure_ascii=False) + "\n")


def rows(path):
    return [json.loads(x) for x in open(path)] if os.path.exists(path) else []


def spent():
    """Every recorded step of every run, plus the steps that were rolled back."""
    if "budget" in CFG:
        return sum(r["cost"] for r in rows(OUT)) + sum(r.get("wasted", 0) for r in rows(os.path.join(ROOT, "events.jsonl")))
    t = 0.0
    for f in os.listdir(os.path.join(HERE, "results")):
        if f.endswith(".jsonl") and "_grades" not in f:
            t += sum(r["cost"] for r in rows(os.path.join(HERE, "results", f)))
    base = os.path.join(BENCH, "threshold")
    return t + sum(r.get("wasted", 0) for d in os.listdir(base) for r in rows(os.path.join(base, d, "events.jsonl")))


# ---------- setup ----------

def diet_script(chain):
    return os.path.join(home(chain), f".claude/plugins/cache/claude-handoff/save-my-tokens/{W.PLUGIN_VERSION}/skills/save-my-tokens/scripts/tool-diet.py")


def diet(chain, *args):
    return subprocess.run(["/usr/bin/python3", "-I", diet_script(chain), *args], env=env(chain), check=True, capture_output=True, text=True).stdout


def diet_file(chain):
    t = tree(chain)
    return os.path.join(home(chain), ".claude/handoffs/tools", f"{os.path.basename(t)[:40]}-{hashlib.sha1(t.encode()).hexdigest()[:8]}.json")


def denied(chain):
    try:
        return json.load(open(os.path.join(tree(chain), ".claude/settings.local.json")))["permissions"]["deny"], json.load(open(diet_file(chain))).get("kept", [])
    except (OSError, ValueError, KeyError):
        return [], []


def setup():
    for c in CHAINS:
        if os.path.exists(home(c)):
            sys.exit(f"{home(c)} exists")
        os.makedirs(home(c) + "/tmp")
        os.makedirs(home(c) + "/.claude")
        os.makedirs(home(c) + "/.claude/handoffs/tools")
        with open(home(c) + "/.claude/handoffs/tools/auto-compact", "w") as f:
            f.write("off\n")  # the harness decides who gets a window; what the plugin asks a summary to keep stays on
        with open(home(c) + "/bash_env", "w") as f:
            f.write("unset CLAUDE_CODE_OAUTH_TOKEN BASH_ENV\n")
        for a in (["marketplace", "add", os.environ.get("BENCH_SOURCE", "lumpen-mya/claude-handoff")], ["install", "save-my-tokens@claude-handoff"]):
            subprocess.run(["claude", "plugin", *a], env=env(c), cwd=home(c), check=True, capture_output=True)
        # must be the measured version, byte for byte
        subprocess.run(["diff", "-r", "-x", ".in_use", "-x", "__pycache__", os.path.join(HERE, "../../plugins/save-my-tokens"),
                        os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(diet_script(c)))))], check=True)
        print(c, diet(c, "on").strip())
        make_tree(c)
        print(c, "ready:", CHAINS[c], len(reqs(c)), "requests,", len(denied(c)[0]), "tools denied")


def make_tree(chain):
    t = tree(chain)
    os.makedirs(t)
    old, W.tree = W.tree, lambda p, a: os.path.join(t, p)
    try:
        for p in CHAINS[chain]:
            W.make_tree(p, "A")  # start state without any trace of the answer; "A": the tool diet is applied to the whole folder below
            shutil.rmtree(os.path.join(t, p, ".git"))
    finally:
        W.tree = old
    g = ["git", "-c", "user.name=bench", "-c", "user.email=bench@localhost", "-c", "init.defaultBranch=main", "-C", t]
    for c in (["init", "-q"], ["add", "-A"], ["commit", "-q", "-m", "Initial projects"]):
        subprocess.run(g + c, check=True, env=env(chain))
    os.makedirs(os.path.dirname(diet_file(chain)), exist_ok=True)
    with open(diet_file(chain), "w") as f:
        json.dump({"sessions": [{"id": f"before-{i}", "used": u} for i, u in enumerate(W.USED_BEFORE)], "added": []}, f)
    diet(chain, "--root", t, "apply", os.path.join(t, ".claude", "settings.local.json"))
    assert len(denied(chain)[0]) > 15, "the tool diet did not start"
    with open(os.path.join(t, ".git/info/exclude"), "a") as f:
        f.write("\n.claude/settings.local.json\n")


# ---------- files of an arm: live, parked, saved ----------

def spots(chain):
    return {"tree": tree(chain), "home": home(chain)}


def parked(chain, arm, kind):
    return os.path.join(ROOT, "park", chain, arm, kind)


def clone(a, b):
    """Copy-on-write copy that is only there under its name once it is complete."""
    shutil.rmtree(b + ".part", ignore_errors=True)
    os.makedirs(os.path.dirname(b), exist_ok=True)
    subprocess.run([*(["cp", "-Rcp"] if W.MAC else W.CP), a, b + ".part"], check=True)
    shutil.rmtree(b, ignore_errors=True)
    os.rename(b + ".part", b)


def activate(chain, arm, arms):
    """Put the arm's files on the live paths. The live arm is the one without a parked copy, so a cut-off swap can be finished."""
    for kind, live in spots(chain).items():
        mine = parked(chain, arm, kind)
        if not os.path.exists(mine):
            continue
        if os.path.exists(live):
            here = [a for a in arms if not os.path.exists(parked(chain, a, kind))]
            assert len(here) == 1, (chain, kind, here)
            os.makedirs(os.path.dirname(parked(chain, here[0], kind)), exist_ok=True)
            os.rename(live, parked(chain, here[0], kind))
        os.rename(mine, live)


def snap(chain):
    return os.path.join(ROOT, "snap", chain)


def save_snap(chain):
    for kind, live in spots(chain).items():
        clone(live, os.path.join(snap(chain), kind))


def restore_snap(chain):
    for kind, live in spots(chain).items():
        clone(os.path.join(snap(chain), kind), live)


def state_path(chain):
    return os.path.join(ROOT, "state", chain + ".json")


def save_state(chain, st):
    os.makedirs(os.path.dirname(state_path(chain)), exist_ok=True)
    with open(state_path(chain) + ".tmp", "w") as f:
        json.dump(st, f)
    os.replace(state_path(chain) + ".tmp", state_path(chain))


# ---------- one claude call ----------

def sandbox(chain):
    q = json.dumps
    return "\n".join(["(version 1)", "(allow default)",
                      f'(deny file-read-data file-write* (subpath {q(os.path.dirname(BENCH))}) (subpath "/Users/Shared") (subpath "/private/tmp/claude-501")'
                      f' (subpath {q(os.path.expanduser("~/.claude"))}) (literal {q(W.TOKEN_FILE)}))',
                      f"(allow file-read-data file-write* (subpath {q(home(chain))}) (subpath {q(tree(chain))}))",
                      f'(allow file-read-data (subpath {q(os.path.join(GRADER, "common", "temp", "node_modules"))}))'])


def send(chain, tag, prompt, how):
    cmd = [*(["/usr/bin/sandbox-exec", "-p", sandbox(chain)] if W.MAC else W.sandbox(None, chain)), "claude", "-p", prompt, *how, "--output-format", "json", "--model", W.MODEL,
           "--strict-mcp-config", "--permission-mode", "acceptEdits", "--allowedTools", W.TOOLS]
    run, t0, err = f"thr-{NAME}-{chain}", time.time(), None
    p = subprocess.Popen(cmd, cwd=tree(chain), env=env(chain, True), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, log = p.communicate(timeout=W.TIMEOUT)
    except subprocess.TimeoutExpired:
        err = "timeout"
        p.terminate()
        try:
            out, log = p.communicate(timeout=15)
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            W.kill_left(run)
            out, log = p.communicate()
    secs, left = round(time.time() - t0, 1), W.kill_left(run)
    os.makedirs(os.path.join(ROOT, "raw"), exist_ok=True)
    with open(os.path.join(ROOT, "raw", f"{chain}-{tag}-{int(t0)}.json"), "w") as f:
        f.write(out)
    try:
        r = json.loads(out)
        return (r[-1] if isinstance(r, list) else r), err, secs, left
    except ValueError:
        return None, err or f"no json, exit {p.returncode}: {log[-300:]}", secs, left


def compactions(chain, sid):
    r = []
    for f in W.session_files(chain, sid):
        if "/subagents/" not in f:
            for line in open(f, encoding="utf-8"):
                if '"compact_boundary"' in line and (d := json.loads(line)).get("subtype") == "compact_boundary":
                    m = d.get("compactMetadata") or {}
                    r.append({"trigger": m.get("trigger"), "before": m.get("preTokens"), "after": m.get("postTokens")})
    return r


def digest(folder):
    h = hashlib.sha1()
    for d, ds, fs in os.walk(folder):
        ds.sort()
        for n in sorted(fs):
            p = os.path.join(d, n)
            if os.path.exists(p):
                h.update(os.path.relpath(p, folder).encode() + b"\0" + hashlib.sha1(open(p, "rb").read()).digest())
    return h.hexdigest()


# ---------- steps ----------

def step(chain, arm, st):
    """Do the arm's next step: a request, or a part of a handoff (note, start) or compaction (ask, compact). One row each."""
    a, allreq = st["arms"][arm], reqs(chain)
    kind, n = a["next"], a["done"]
    project, k, task = allreq[n] if kind == "request" else (None, None, None)
    if kind == "request":
        n += 1
        prompt = (PREFACE if n == 1 else "") + f"Project `{project}/`: {task['description']}"
    else:
        prompt = {"note": NOTE, "start": START, "ask": ASK, "compact": f"/compact {a.get('line')}"}[kind]
    if a["sid"] is None:
        a["sid"] = str(uuid.uuid4())
        how = ["--session-id", a["sid"]]
        a["total"], a["seen"] = {"cost": 0.0, "models": {}}, []
        a["how"] = how
    how = a.pop("how", None) or ["--resume", a["sid"]]
    before, busy, note0 = denied(chain), not port_free(ports(chain)), read(os.path.join(tree(chain), "handoff.md"))
    old = len(compactions(chain, a["sid"]))
    tries = blocked = 0
    while True:
        save_snap(chain)
        a["how"], a["sending"] = how, True  # a cut-off step is sent again the same way
        save_state(chain, st)
        started = time.time()
        r, err, secs, left = send(chain, f"{arm}-{n:03d}-{kind}", prompt, how)
        if kind != "compact" and r and not r.get("is_error") and not err and not (r.get("usage") or {}).get("output_tokens") and not blocked:
            blocked = 1  # the plugin's idle guard asks for the same message once more
            event(run=f"{chain}-{arm}", request=n, kind=kind, what="no output: sent again", result=str(r.get("result"))[:200])
            r, err, more, l2 = send(chain, f"{arm}-{n:03d}-{kind}", prompt, ["--resume", a["sid"]])
            secs, left = secs + more, left + l2
        bad = W.limited(r) or (err != "timeout" and (r is None or r.get("api_error_status")))
        if not bad and kind == "compact" and len(compactions(chain, a["sid"])) == old:
            bad, err = True, "nothing was compacted"
        if not bad and kind == "note" and read(os.path.join(tree(chain), "handoff.md")) == note0:
            bad, err = True, "no note was written"
        if not bad:
            break
        wasted = max(0, ((r or {}).get("total_cost_usd") or W.cost_state(chain, a["sid"])["cost"]) - a["total"]["cost"])
        event(run=f"{chain}-{arm}", request=n, kind=kind, what="limit" if W.limited(r) else "error", status=(r or {}).get("api_error_status"), error=err,
              result=str((r or {}).get("result"))[:300], wasted=wasted)
        restore_snap(chain)
        a["sending"], a["redo"] = False, True
        save_state(chain, st)
        tries += 1
        if W.limited(r) or tries == 3:
            stop.set()
            print(chain, arm, n, kind, "STOPPED:", "usage limit or login" if W.limited(r) else err, str((r or {}).get("result"))[:200], flush=True)
            return False
        time.sleep(60 * tries)
    rec, context, first, cmds, ids = W.read_session(chain, a["sid"], set(a["seen"]))
    base = a["total"]
    total = {"cost": r["total_cost_usd"], "models": r["modelUsage"]} if r and r.get("modelUsage") is not None else W.cost_state(chain, a["sid"])
    row = {"chain": chain, "arm": arm, "kind": kind, "request": n, "project": project, "task": k, "sid": a["sid"], "started": time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(started)),
           "gap_secs": round(started - a["ended"], 1) if a.get("ended") else None}
    if total["cost"] > base["cost"]:  # running totals of the conversation, a fork's include the original's
        ms = {m: {f: u.get(v, 0) - base["models"].get(m, {}).get(v, 0) for f, v in W.FIELDS.items()} for m, u in total["models"].items()}
        row.update({f: sum(m[f] for m in ms.values()) for f in W.FIELDS}, cost=round(total["cost"] - base["cost"], 6), source="json" if r else "cost-state", models=[m for m, u in ms.items() if any(u.values())])
        a["total"] = total
    else:
        row.update({f: rec[f] for f in W.FIELDS}, cost=round(rec["cost"], 6), source="session record", models=None)
    done = compactions(chain, a["sid"])[old:]
    row.update(context=context if context is not None else (done[-1]["after"] if done else None), compactions=done, handoffs=a["moves"], secs=secs,
               error=err or (r.get("subtype") if r and r.get("is_error") else None), record=rec, first_call=first, blocked=blocked, redone=bool(a.pop("redo", False)),
               tools={t: sum(c[0] == t for c in cmds) for t in sorted({c[0] for c in cmds})}, port_busy=busy, left_running=left,
               denied=len(before[0]), denied_changed=denied(chain) != before, forked=arm != "N" and "--fork-session" in how)
    bash = [c[1].get("command", "") for c in cmds if c[0] == "Bash"]
    row["outside"] = sum(bool(re.search(r"web-?bench\.|bytedance|bench-work/(upstream|grader/(?!common)|threshold/[^/]+/(park|src|snap))", b)) for b in bash)
    row["other_ports"] = sorted({p for b in bash for m in re.findall(r"(?:localhost|127\.0\.0\.1|0\.0\.0\.0):(\d{4,5})|(?:--port|-p|http\.server)[ =](\d{4,5})", b) for p in m if p and int(p) != ports(chain)})
    if kind == "note":
        t = read(os.path.join(tree(chain), "handoff.md"))
        new = t[len(note0):] if t.startswith(note0) else t
        row["note"] = {"lines": t.count("\n"), "new_lines": new.count("\n"), "chars": len(t), "kept_old": t.startswith(note0), "headings": sum(bool(re.search(rf"^\W*{i}\. ", new, re.M)) for i in range(1, 8))}
    if kind == "request":
        frozen, src = a["frozen"], lambda p: os.path.join(tree(chain), p, "src")
        touched = [p for p in frozen if digest(src(p)) != frozen[p]]
        for p in [project, *touched]:
            d = os.path.join(ROOT, "src", f"{chain}-{arm}", f"{n:03d}", p)
            shutil.rmtree(d, ignore_errors=True)
            shutil.copytree(src(p), d, symlinks=False, ignore_dangling_symlinks=True)
        for p in touched + ([project] if n == len(allreq) or allreq[n][0] != project else []):
            frozen[p] = digest(src(p))
        row["touched"] = touched
    # what comes next
    a.update(sending=False, seen=sorted(set(a["seen"]) | ids), ended=started + secs)
    a.pop("how", None)
    if kind == "request":
        a["done"] = n
        if arm[0] in "HK" and n < last_req(chain) and (context or 0) > LIMITS[arm]:
            a["next"] = "ask" if arm[0] == "K" else "note"
    elif kind == "note":
        a.update(next="start", sid=None, moves=a["moves"] + 1)
    elif kind == "ask":
        text = str(r.get("result"))
        m = re.search(r"/compact[ \t]+([^\n`]+)", text)
        a.update(next="compact", line=(m[1] if m else " ".join(text.split())).strip(), moves=a["moves"] + 1)
        row["line_ok"] = bool(m)
    else:
        a["next"] = "request"
    if arm == "N" and kind == "request" and n < last_req(chain):
        for x in LIMITS:
            if x not in st["arms"] and (context or 0) > LIMITS[x]:
                for s, live in spots(chain).items():
                    clone(live, parked(chain, x, s))
                if x[0] == "W":
                    p = os.path.join(parked(chain, x, "home"), ".claude", "settings.json")
                    with open(p) as f:
                        own = json.load(f)
                    with open(p, "w") as f:
                        json.dump({**own, "autoCompactWindow": int(x[1:]) * 1000}, f, indent=2)
                sid = str(uuid.uuid4())
                st["arms"][x] = {**json.loads(json.dumps(a)), "next": {"K": "ask", "H": "note", "W": "request"}[x[0]], "sid": sid, "fresh": True,
                                 "how": ["--resume", a["sid"], "--fork-session", "--session-id", sid]}
                row.setdefault("forks", []).append(x)
    if a.get("fresh") and a["next"] in ("start", "request"):
        a["fresh"] = False
    st["last"] = [arm, kind, n]
    with lock, open(OUT, "a") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")
    save_state(chain, st)
    for p in [project, *row.get("touched", [])] if kind == "request" else []:
        jobs.put((chain, arm, n, p, k if p == project else len(tasks(p))))
    print(chain, arm, n, kind, project or "", row["error"] or "ok", f"${row['cost']:.4f}", f"ctx {row['context']}", f"{secs}s", "FORK " + " ".join(row["forks"]) if row.get("forks") else "", flush=True)
    return True


def read(path):
    try:
        return open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def chain_run(chain):
    if os.path.exists(state_path(chain)):
        st = json.load(open(state_path(chain)))
    else:
        st = {"arms": {"N": {"sid": None, "done": 0, "next": "request", "total": None, "seen": [], "frozen": {}, "moves": 0, "ended": None}}}
        save_state(chain, st)
    cut = next((x for x, a in st["arms"].items() if a.get("sending")), None)
    if cut:
        a = st["arms"][cut]
        # a row written without its state cannot be told from a finished step by the state: drop that row, the step is done again
        rs = rows(OUT)
        keep = [r for r in rs if not (r["chain"] == chain and r["arm"] == cut and r["kind"] == a["next"] and r["request"] == a["done"] + (a["next"] == "request"))]
        W.kill_left(f"thr-{NAME}-{chain}")
        lost = max([r["cost"] for r in rs if r not in keep], default=0) or max(0, W.cost_state(chain, a["sid"])["cost"] - a["total"]["cost"])
        event(run=f"{chain}-{cut}", kind=a["next"], request=a["done"], what="cut off earlier: rolled back", dropped=len(rs) - len(keep), wasted=lost)
        if len(keep) < len(rs):
            with lock:
                with open(OUT + ".tmp", "w") as f:
                    f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in keep)
                os.replace(OUT + ".tmp", OUT)
        restore_snap(chain)
        a.update(sending=False, redo=True)
        save_state(chain, st)
    while not stop.is_set():
        with trimming:
            steps[0] += 1
            if steps[0] % 15 == 0:
                trim()
        last = last_req(chain)
        # A fresh copy hands off at once, while the cache of the original is warm; then N to its end; then the others one by one.
        # W arms take turns with N instead: the cache of a conversation that waits for more than an hour is gone.
        todo = sorted((not a.get("fresh", False), a["done"] if any(x[0] == "W" for x in LIMITS) else 0, x != "N", x) for x, a in st["arms"].items() if a["done"] < last)
        if not todo:
            return
        if (s := spent()) >= BUDGET:
            stop.set()
            print(f"STOPPED: ${s:.2f} spent, the limit is ${BUDGET}", flush=True)
            return
        arm = todo[0][-1]
        activate(chain, arm, st["arms"])
        if not step(chain, arm, st):
            return


def grader(i):
    while (j := jobs.get()) is not None:
        chain, arm, n, p, upto = j
        t = time.time()
        try:
            for _ in range(2):
                g = grade(p, os.path.join(ROOT, "src", f"{chain}-{arm}", f"{n:03d}", p), upto, f"T{i}", 45000 + i + (10 if NAME != "main" else 0))
                if g["pass"] is not None:
                    break
        except Exception as e:  # noqa: BLE001  a grading problem must not end the run; the row says so and can be redone
            g = {"pass": None, "error": repr(e)[:300]}
        with lock, open(GRADES, "a") as f:
            f.write(json.dumps({"chain": chain, "arm": arm, "request": n, "project": p, "upto": upto, "secs": round(time.time() - t, 1), **g}) + "\n")
        jobs.task_done()


def main():
    if not os.path.exists(W.TOKEN_FILE) and "CLAUDE_CODE_OAUTH_TOKEN" not in os.environ:
        sys.exit("token file is missing")
    got = {(g["chain"], g["arm"], g["request"], g["project"]) for g in rows(GRADES) if g["pass"] is not None}
    for r in rows(OUT):
        if r["kind"] == "request":
            for p in [r["project"], *r["touched"]]:
                if (r["chain"], r["arm"], r["request"], p) not in got:
                    jobs.put((r["chain"], r["arm"], r["request"], p, r["task"] if p == r["project"] else len(tasks(p))))
    ts = [threading.Thread(target=grader, args=(i,)) for i in range(GRADERS)]
    for t in ts:
        t.start()
    try:
        with cf.ThreadPoolExecutor(len(CHAINS)) as ex:
            for f in [ex.submit(chain_run, c) for c in CHAINS]:
                try:
                    f.result()
                except BaseException:
                    stop.set()
                    raise
    finally:
        for _ in ts:
            jobs.put(None)
        for t in ts:
            t.join()
    print("spent so far", round(spent(), 4), "stopped" if stop.is_set() else "finished", flush=True)
    sys.exit(3 if stop.is_set() else 0)


if __name__ == "__main__":
    os.makedirs(ROOT, exist_ok=True)
    setup() if sys.argv[1] == "setup" else main()
