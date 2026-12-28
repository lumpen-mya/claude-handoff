#!/usr/bin/env python3
"""Same tasks, same model, Antigravity's command line with and without the plugin.

  run.py                 print the size of the comparison; nothing is run
  run.py --dry-run       go through everything against a stand-in server (no sign-in, no cost)
  run.py --go            the real thing, with the account `agy` is signed in to
  run.py --report FILE   print the tables of a results file again

A run that was cut short goes on where it stopped: finished cells in <out>/results.jsonl are skipped.
Tasks, grader and tables are those of ../codex-abc.
"""
import argparse
import http.server
import importlib.util
import json
import os
import re
import secrets
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CODEX = os.path.join(os.path.dirname(HERE), "codex-abc")
REPO = os.path.dirname(os.path.dirname(HERE))
PLUGIN = os.path.join(REPO, "plugins", "save-my-tokens")
spec = importlib.util.spec_from_file_location("codex_abc", os.path.join(CODEX, "run.py"))
shared = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shared)
tasks = shared.tasks

# setup -> (plugin?, the five-tool agent of antigravity/light.md?). The "light" ones are extra: ask with --setups.
SETUPS = {"plain": (False, False), "plugin": (True, False), "plugin-light": (True, True), "plain-light": (False, True)}
shared.SETUPS, shared.FIRST = SETUPS, 13000  # tokens of a plain first request, measured
DROP = ("CLAUDE", "CODEX", "GROK", "CURSOR", "PLUGIN", "HANDOFF", "LOOP_GUARD", "REPO_FACTS", "CONTEXT_GUARD", "IDLE_GUARD")


# ---------- stand-in server for --dry-run
class Fake(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    steps, sizes = [], []

    def log_message(self, *a):
        pass

    def reply(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(b'{"models":[]}')

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        if "enerateContent" not in self.path:
            return self.reply(b"{}")
        ask, n, before, step = json.loads(raw or b"{}"), len(raw) // 4, 0, "say:title"
        if ask.get("tools"):  # not one of the small requests for a title
            step, before = self.steps[min(len(self.sizes), len(self.steps) - 1)], self.sizes[-1] if self.sizes else 0
            self.sizes.append(n)
        part = {"text": step[4:]} if step.startswith("say:") else {"functionCall": {
            "id": f"c{len(self.sizes)}", "name": "run_command", "args": {"CommandLine": step, "WaitMsBeforeAsync": 10000, "toolSummary": "step"}}}
        out = {"candidates": [{"index": 0, "content": {"role": "model", "parts": [part]}, "finishReason": "STOP"}], "modelVersion": "stand-in", "responseId": f"r{len(self.sizes)}",
               "usageMetadata": {"promptTokenCount": n, "candidatesTokenCount": 50, "totalTokenCount": n + 50, "cachedContentTokenCount": min(before, n)}}
        if "stream" in self.path:
            return self.reply(f"data: {json.dumps(out)}\r\n\r\n".encode(), "text/event-stream")
        self.reply(json.dumps(out).encode())


# ---------- setups
def project(work, notes, setup):
    """The setup goes into the run's own project folder. Nothing is installed in ~/.gemini."""
    plugin, light = SETUPS[setup]
    if plugin:
        to = os.path.join(work, ".agents", "plugins", "save-my-tokens")
        os.makedirs(to)
        for name in (".antigravity-plugin", "rules", "skills"):
            shutil.copytree(os.path.join(PLUGIN, name), os.path.join(to, name), ignore=shutil.ignore_patterns("__pycache__"))
        with open(os.path.join(PLUGIN, "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)

        def own_home(x):  # the plugin's logs and facts of a run stay out of the user's; each start leaves a line
            if isinstance(x, dict):
                return {k: f"echo >> '{notes}/started'; HOME='{notes}' {v}" if k == "command" else own_home(v) for k, v in x.items()}
            return [own_home(v) for v in x] if isinstance(x, list) else x
        with open(os.path.join(to, "hooks.json"), "w", encoding="utf-8") as f:
            json.dump(own_home(hooks), f)
    if light:
        os.makedirs(os.path.join(work, ".agents", "agents"))
        shutil.copy(os.path.join(REPO, "antigravity", "light.md"), os.path.join(work, ".agents", "agents", "light.md"))


def check_user_setup(a):
    """The user's own Antigravity settings apply to every run, so the plugin must not be active there."""
    p = subprocess.run([a.agy, "plugin", "list", "--json"], capture_output=True, text=True, env=a.env)
    try:
        found = [x for x in json.loads(p.stdout) or [] if x.get("name") == "save-my-tokens" and x.get("enabled")]
    except ValueError:
        found = []
    if found:
        sys.exit("save-my-tokens is active for all projects, so there would be no plain setup. For the time of the comparison:\n"
                 "  agy plugin disable save-my-tokens      (afterwards: agy plugin enable save-my-tokens)")


def hide(text):
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<mail>", text)
    return re.sub(r"\b(eyJ|ya29\.|AIza)[\w.-]{16,}|\b[A-Za-z0-9_]{60,}\b", "<secret>", text)


# ---------- one run
def session(home, conversation):
    """Requests, folded results and subagents, from the transcript of this run."""
    path = os.path.join(home, ".gemini", "antigravity-cli", "brain", conversation or "-", ".system_generated", "logs", "transcript_full.jsonl")
    got = {"requests": 0, "folded_outputs": 0, "subagents": 0}
    if os.path.isfile(path):
        for line in open(path, encoding="utf-8", errors="replace"):
            d = json.loads(line)
            if d.get("type") == "PLANNER_RESPONSE":
                got["requests"] += 1
                got["subagents"] += sum(c.get("name") == "invoke_subagent" for c in d.get("tool_calls") or [])
            else:
                got["folded_outputs"] += len(re.findall(r"lines folded.{0,80}full output:|repeated lines removed", d.get("content") or ""))
    return got


def one(a, root, setup, task, rep):
    rid = secrets.token_hex(6)  # folders carry this, not the setup
    work, notes = os.path.join(root, "w-" + rid), os.path.join(root, "n-" + rid)
    row = {"id": rid, "setup": setup, "task": task, "rep": rep, "model": a.model, "effort": a.effort, "dry_run": a.dry_run, "agy": a.version}
    os.makedirs(work)
    os.makedirs(notes)
    tasks.TASKS[task][0](work)
    subprocess.run(["git", "init", "-q", work], check=True)  # Antigravity looks for .agents up to the repository's root
    project(work, notes, setup)
    args = [a.agy, "-p", tasks.TASKS[task][1], "--model", a.model, "--output-format", "json", "--no-server", "--dangerously-skip-permissions"]
    args += (["--effort", a.effort] if a.effort != "default" else []) + (["--agent", "light"] if SETUPS[setup][1] else [])
    if a.dry_run:
        Fake.steps, Fake.sizes = shared.fake_steps(task, rep), []
    start = time.time()
    p = subprocess.Popen(args, cwd=work, env=a.env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True)
    try:
        out, err = p.communicate(timeout=a.timeout)
        row["exit"] = p.returncode
    except subprocess.TimeoutExpired:
        p.terminate()
        try:
            out, err = p.communicate(timeout=20)
        except subprocess.TimeoutExpired:
            out = err = ""
        row["exit"] = "timeout"
    finally:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # helpers it left behind
        except OSError:
            pass
    row["seconds"] = round(time.time() - start, 1)
    for name, text in (("json", out), ("err", err)):
        with open(os.path.join(a.out, "logs", f"{rid}.{name}"), "w", encoding="utf-8") as f:
            f.write(hide(text))
    try:
        res = json.loads(out)
    except ValueError:
        res = {}
    use = res.get("usage") or {}
    new, read = use.get("input_tokens") or 0, use.get("cache_read_tokens") or 0  # Antigravity's input_tokens leaves the cached part out
    row.update(input_tokens=new + read, new_input_tokens=new, cached_input_tokens=read, output_tokens=use.get("output_tokens") or 0,
               reasoning_tokens=use.get("thinking_tokens") or 0, conversation=res.get("conversation_id"), **session(a.env["HOME"], res.get("conversation_id")))
    started = os.path.join(notes, "started")
    row["plugin_hooks"] = len(open(started).readlines()) if os.path.exists(started) else 0
    if row["exit"] != 0 or res.get("status") != "SUCCESS":
        row["problem"] = hide(str(res.get("error") or err.strip() or out.strip() or "no message"))[-300:]
    # No answer from the model at all (sign-in, usage limit, network) is not a failed task: it is repeated later.
    limit = re.search(r"usage limit|rate.?limit|quota|exhausted|\b429\b|\b401\b|unauthenticated|authentication|not signed in", row.get("problem", ""), re.I)
    row["ran"] = row["exit"] == "timeout" or (row["input_tokens"] > 0 and not limit)
    if row["ran"] and SETUPS[setup][0] and not row["plugin_hooks"]:
        row.update(ran=False, problem="the plugin did not load")
    shutil.rmtree(os.path.join(work, ".agents"), ignore_errors=True)  # the grader does not get to see the setup
    g = subprocess.run([sys.executable, os.path.join(CODEX, "grade.py"), task, work], capture_output=True, text=True)
    row.update(json.loads(g.stdout) if g.returncode == 0 else {"passed": False, "why": "grader error: " + g.stderr[-200:]})
    if a.dry_run and sum(Fake.sizes) != row["input_tokens"]:
        row["why"] += f" (server counted {sum(Fake.sizes)} input tokens)"
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(notes, ignore_errors=True)
    return row


def report(rows):
    shared.report(rows)
    ran = {(r["setup"], r["task"], r["rep"]): r for r in rows if r["ran"]}
    print("\nthe same input, new and re-read from the cache apart (the API charges less for a cache read):")
    for s in SETUPS:
        both = [(ran[("plain", t, n)], r) for (x, t, n), r in ran.items() if x == s and ("plain", t, n) in ran]
        for f in ("new_input_tokens", "cached_input_tokens") if both and s != "plain" else ():
            p, q = sum(x[f] for x, _ in both), sum(y[f] for _, y in both)
            print(f"  {s:<15}{f:<20}{p:>12,} -> {q:>12,}  ({100 * (q - p) / max(p, 1):+.1f}%, {len(both)} pairs)")
    late = [r for r in ran.values() if r["exit"] == "timeout"]
    if late:
        print("\nno token counts for runs that hit the time limit: " + ", ".join(f"{r['task']}/{r['setup']}/round {r['rep']}" for r in late))
    if any(r["subagents"] for r in ran.values()):
        print("\nsome runs started subagents; whether Antigravity's totals include those is not known: "
              + ", ".join(f"{r['task']}/{r['setup']}/round {r['rep']}" for r in ran.values() if r["subagents"]))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", metavar="FILE")
    ap.add_argument("--agy", default=shutil.which("agy") or os.path.expanduser("~/.gemini/bin/agy"), help="the agy command")
    ap.add_argument("--out", default="antigravity-abc-results")
    ap.add_argument("--runs", type=int, default=1, help="rounds: runs per task and setup")
    ap.add_argument("--setups", default="plain,plugin", help="any of: " + ", ".join(SETUPS))
    ap.add_argument("--tasks", default=",".join(tasks.TASKS))
    ap.add_argument("--model", default="gemini-4-neon-medium", help="see `agy models`")
    ap.add_argument("--effort", default="default", help="reasoning effort, if not part of the model's name")
    ap.add_argument("--timeout", type=int, default=1200, help="seconds per run")
    a = ap.parse_args()
    if a.report:
        return report([json.loads(l) for l in open(a.report, encoding="utf-8")])
    a.setups, a.tasks = a.setups.split(","), a.tasks.split(",")
    if set(a.setups) - set(SETUPS) or set(a.tasks) - set(tasks.TASKS):
        ap.error("unknown setup or task")
    order = shared.plan(a)
    fresh = sum(shared.FIRST + tasks.TASKS[t][2] * tasks.TASKS[t][3] for _, t, _ in order)
    print(f"of the input, about {fresh / 1e6:.1f}M tokens are new, the rest is re-read from the cache")
    if not (a.go or a.dry_run):
        return print("\nnothing was run. --dry-run tries it without a sign-in, --go starts it.")
    if a.go and a.dry_run:
        ap.error("--go or --dry-run, not both")
    if not shutil.which(a.agy):
        ap.error(f"{a.agy} not found: give the agy command with --agy")
    a.out = os.path.abspath(a.out + ("-dry" if a.dry_run else ""))
    os.makedirs(os.path.join(a.out, "logs"), exist_ok=True)
    results = os.path.join(a.out, "results.jsonl")
    if a.dry_run and os.path.exists(results):
        os.remove(results)
    rows = [json.loads(l) for l in open(results, encoding="utf-8")] if os.path.exists(results) else []
    have = {(r["setup"], r["task"], r["rep"], r["model"], r["effort"]) for r in rows if r["ran"]}
    order = [c for c in order if (*c, a.model, a.effort) not in have]
    a.env = {k: v for k, v in os.environ.items() if not k.startswith(DROP)}
    a.env["AGY_CLI_DISABLE_AUTO_UPDATE"] = "1"  # one version from the first run to the last
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that the clean-up below runs
    root, idle = os.path.realpath(tempfile.mkdtemp(prefix="agy-abc-")), 0
    try:
        if a.dry_run:
            srv = shared.Server(("127.0.0.1", 0), Fake)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            a.env = {k: v for k, v in a.env.items() if not k.startswith(("GEMINI", "GOOGLE", "ANTIGRAVITY"))}
            a.env.update(HOME=os.path.join(root, "home"), GEMINI_API_KEY="stand-in", GOOGLE_GEMINI_BASE_URL=f"http://127.0.0.1:{srv.server_address[1]}")
            os.makedirs(os.path.join(root, "home", ".gemini", "antigravity-cli"))
            with open(os.path.join(root, "home", ".gemini", "antigravity-cli", "settings.json"), "w", encoding="utf-8") as f:
                json.dump({"modelProvider": "gemini"}, f)
        a.version = subprocess.run([a.agy, "--version"], capture_output=True, text=True, env=a.env).stdout.strip()
        check_user_setup(a)
        for c in order:  # one at a time: they share one account, and wall times stay comparable
            r = one(a, root, *c)
            rows.append(r)
            with open(results, "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"{r['task']:<9}{r['setup']:<15}round {r['rep']}  {('passed' if r['passed'] else 'FAILED') if r['ran'] else 'DID NOT RUN'}  {r['requests']} requests, "
                  f"{r['new_input_tokens']:,} new in, {r['cached_input_tokens']:,} cached, {r['output_tokens']:,} out, {r['seconds']} s", flush=True)
            idle = 0 if r["ran"] else idle + 1
            if idle == 2:
                print("\nstopped: two runs in a row did not count (sign-in, model name, usage limit, network or plugin). Start the same command again to go on.")
                print(r.get("problem", ""))
                break
    finally:
        shutil.rmtree(root, ignore_errors=True)
    report(rows)
    print(f"\nrows: {results}")


if __name__ == "__main__":
    main()
