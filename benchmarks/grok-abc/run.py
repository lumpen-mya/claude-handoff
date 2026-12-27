#!/usr/bin/env python3
"""Same tasks, same model, three setups of Grok Build: plain, with the plugin, with the plugin and ten tools left out.

  run.py                        print the size of the comparison; nothing is run
  run.py --dry-run              go through everything against a stand-in server (no sign-in, no cost)
  run.py --go --login FOLDER    the real thing. FOLDER is a GROK_HOME you signed in to:
                                mkdir -p FOLDER && GROK_HOME=FOLDER grok login
  run.py --report FILE          print the tables of a results file again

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
import uuid

HERE = os.path.dirname(os.path.abspath(__file__))
CODEX = os.path.join(os.path.dirname(HERE), "codex-abc")
PLUGIN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "plugins", "save-my-tokens")
spec = importlib.util.spec_from_file_location("codex_abc", os.path.join(CODEX, "run.py"))
shared = importlib.util.module_from_spec(spec)
spec.loader.exec_module(shared)
tasks = shared.tasks

LEFT_OUT = ("reference_to_video,image_to_video,image_gen,image_edit,send_feedback,workflow,"
            "scheduler_create,scheduler_delete,scheduler_list,monitor")
# setup -> (plugin?, more arguments). "plain-light" is extra: ask for it with --setups.
SETUPS = {"plain": (False, []), "plugin": (True, []), "plugin-light": (True, ["--disallowed-tools", LEFT_OUT]),
          "plain-light": (False, ["--disallowed-tools", LEFT_OUT])}
shared.SETUPS, shared.FIRST = SETUPS, 12000  # tokens of a plain first request, about 47,500 characters / 4
DROP = ("GROK", "XAI", "CLAUDE", "CODEX", "CURSOR", "OPENAI", "ANTHROPIC", "PLUGIN", "HANDOFF")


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
        self.reply(b'{"object":"list","data":[]}')

    def do_POST(self):
        raw = self.rfile.read(int(self.headers.get("content-length", 0)))
        ask, n, before, step = json.loads(raw or b"{}"), len(raw) // 4, 0, "say:title"
        if len(ask.get("tools") or []) > 1:  # not one of the small requests for a title or a summary line
            step, before = self.steps[min(len(self.sizes), len(self.steps) - 1)], self.sizes[-1] if self.sizes else 0
            self.sizes.append(n)
        if step.startswith("say:"):
            delta, end = {"role": "assistant", "content": step[4:]}, "stop"
        else:
            call = {"name": "run_terminal_command", "arguments": json.dumps({"command": step, "description": "step"})}
            delta, end = {"role": "assistant", "tool_calls": [{"index": 0, "id": f"c{len(self.sizes)}", "type": "function", "function": call}]}, "tool_calls"
        use = {"prompt_tokens": n, "completion_tokens": 50, "total_tokens": n + 50, "prompt_tokens_details": {"cached_tokens": min(before, n)}}
        base = {"id": "x", "created": 1, "model": ask.get("model")}
        if not ask.get("stream"):
            return self.reply(json.dumps({**base, "object": "chat.completion", "usage": use, "choices": [{"index": 0, "message": delta, "finish_reason": end}]}).encode())
        parts = [{"choices": [{"index": 0, "delta": delta, "finish_reason": None}]}, {"choices": [{"index": 0, "delta": {}, "finish_reason": end}], "usage": use}]
        self.reply(("".join("data: " + json.dumps({**base, "object": "chat.completion.chunk", **p}) + "\n\n" for p in parts) + "data: [DONE]\n\n").encode(), "text/event-stream")


# ---------- setups
def user_home(folder, plugin):
    """The run's own home folder. Grok also loads plugins installed for Claude Code, from ~/.claude: so the setup
    lives here, and nothing is ever installed in, or copied out of, the folder with the sign-in."""
    os.makedirs(folder)
    if plugin:
        to = os.path.join(folder, ".claude", "plugins", "cache", "claude-handoff", "save-my-tokens")
        shutil.copytree(PLUGIN, to)
        for name, data in (("plugins/installed_plugins.json", {"version": 2, "plugins": {"save-my-tokens@claude-handoff": [{"scope": "user", "installPath": to}]}}),
                           ("settings.json", {"enabledPlugins": {"save-my-tokens@claude-handoff": True}})):
            with open(os.path.join(folder, ".claude", name), "w", encoding="utf-8") as f:
                json.dump(data, f)


def check_login(folder):
    """Looks at file names only, never into the files."""
    if not os.path.isfile(os.path.join(folder, "auth.json")):
        sys.exit(f"no sign-in found in {folder}. Sign in with:\n  GROK_HOME={folder} grok login")
    if any("save-my-tokens" in n for d in ("installed-plugins", "plugins") for n in (os.listdir(os.path.join(folder, d)) if os.path.isdir(os.path.join(folder, d)) else [])):
        sys.exit("save-my-tokens is installed in that folder, so there would be no plain setup. Use a folder of its own.")
    return folder


def hide(text):
    text = re.sub(r"[\w.+-]+@[\w-]+\.[\w.-]+", "<mail>", text)
    return re.sub(r"\b(eyJ|xai-|sk-)[\w.-]{16,}|\b[A-Za-z0-9_]{60,}\b", "<secret>", text)


# ---------- one run
def session(login, sid):
    """Hook runs of the plugin and folded results, from the session file of this run."""
    hooks = folds = 0
    for d, _, files in os.walk(os.path.join(login, "sessions")):
        if os.path.basename(d) == sid:
            for name, what in (("updates.jsonl", '"name":"plugin/save-my-tokens/'), ("chat_history.jsonl", "")):
                if name in files:
                    text = open(os.path.join(d, name), encoding="utf-8", errors="replace").read()
                    hooks += text.count(what) if what else 0
                    folds += 0 if what else len(re.findall(r"lines folded.{0,80}full output:|repeated lines removed", text))
    return {"plugin_hooks": hooks, "folded_outputs": folds}


def one(a, root, login, setup, task, rep):
    rid = secrets.token_hex(6)  # folders carry this, not the setup
    home, work = os.path.join(root, "h-" + rid), os.path.join(root, "w-" + rid)
    plugin, more = SETUPS[setup]
    row = {"id": rid, "setup": setup, "task": task, "rep": rep, "model": a.model, "effort": a.effort, "dry_run": a.dry_run}
    user_home(home, plugin)
    os.makedirs(work)
    tasks.TASKS[task][0](work)
    sid = str(uuid.uuid4())
    args = [a.grok, "-p", tasks.TASKS[task][1], "-m", a.model, "-s", sid, "--output-format", "json", "--always-approve", "--trust", "--no-memory",
            "--sandbox", "workspace", "--max-turns", str(a.max_turns), *more] + (["--effort", a.effort] if a.effort != "default" else [])
    env = {k: v for k, v in os.environ.items() if not k.startswith(DROP)}
    env.update(HOME=home, GROK_HOME=login, SHELL="/bin/zsh" if os.path.exists("/bin/zsh") else "/bin/bash")
    if a.dry_run:
        Fake.steps, Fake.sizes = shared.fake_steps(task, rep), []
        env["STAND_IN_KEY"] = "stand-in"
    start = time.time()
    p = subprocess.Popen(args, cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True)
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
    read, wrote = use.get("cache_read_input_tokens") or 0, use.get("cache_creation_input_tokens") or 0
    row.update(requests=sum(m.get("modelCalls") or 0 for m in (res.get("modelUsage") or {}).values()) or res.get("num_turns") or 0,
               input_tokens=(use.get("input_tokens") or 0) + read + wrote,  # Grok's input_tokens leaves the cached part out
               cached_input_tokens=read, output_tokens=use.get("output_tokens") or 0, reasoning_tokens=use.get("reasoning_tokens") or 0,
               cost_usd=res.get("total_cost_usd"), usage_incomplete=bool(res.get("usage_is_incomplete")), stop=res.get("stopReason"), **session(login, sid))
    if row["exit"] != 0:
        row["problem"] = hide(str(res.get("error") or res.get("message") or err.strip() or out.strip() or "no message"))[-300:]
    # No answer from the model at all (sign-in, usage limit, network) is not a failed task: it is repeated later.
    limit = re.search(r"usage limit|rate.?limit|quota|\b429\b|\b401\b|unauthorized|not signed in", row.get("problem", ""), re.I)
    row["ran"] = row["exit"] == "timeout" or (row["input_tokens"] > 0 and not limit)
    if row["ran"] and bool(row["plugin_hooks"]) != plugin:
        row.update(ran=False, problem="the plugin did not load" if plugin else "the plugin loaded in a plain run")
    g = subprocess.run([sys.executable, os.path.join(CODEX, "grade.py"), task, work], capture_output=True, text=True)
    row.update(json.loads(g.stdout) if g.returncode == 0 else {"passed": False, "why": "grader error: " + g.stderr[-200:]})
    if a.dry_run and Fake.sizes and sum(Fake.sizes) != row["input_tokens"]:
        row["why"] += f" (server counted {sum(Fake.sizes)} input tokens)"
    shutil.rmtree(home, ignore_errors=True)
    shutil.rmtree(work, ignore_errors=True)
    return row


def report(rows):
    shared.report(rows)
    ran = [r for r in rows if r["ran"]]
    short = [r for r in ran if r["usage_incomplete"] or not r["input_tokens"]]
    if short:
        print("\nGrok did not report all tokens of these runs, so their setup looks cheaper than it was: "
              + ", ".join(f"{r['task']}/{r['setup']}/round {r['rep']}" for r in short))
    if ran and all(r["cost_usd"] is not None for r in ran):
        print("\ncost as Grok reports it: " + ", ".join(f"{s} ${sum(r['cost_usd'] for r in ran if r['setup'] == s):.2f}" for s in SETUPS if any(r["setup"] == s for r in ran)))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", metavar="FILE")
    ap.add_argument("--login", metavar="FOLDER")
    ap.add_argument("--grok", default=shutil.which("grok") or os.path.expanduser("~/.grok/bin/grok"), help="the grok command")
    ap.add_argument("--out", default="grok-abc-results")
    ap.add_argument("--runs", type=int, default=1, help="rounds: runs per task and setup")
    ap.add_argument("--setups", default="plain,plugin,plugin-light", help="any of: " + ", ".join(SETUPS))
    ap.add_argument("--tasks", default=",".join(tasks.TASKS))
    ap.add_argument("--model", default="grok-4.7")
    ap.add_argument("--effort", default="default", help="reasoning effort, if the model has levels")
    ap.add_argument("--max-turns", type=int, default=80)
    ap.add_argument("--timeout", type=int, default=1200, help="seconds per run")
    a = ap.parse_args()
    if a.report:
        return report([json.loads(l) for l in open(a.report, encoding="utf-8")])
    a.setups, a.tasks = a.setups.split(","), a.tasks.split(",")
    if set(a.setups) - set(SETUPS) or set(a.tasks) - set(tasks.TASKS):
        ap.error("unknown setup or task")
    order = shared.plan(a)
    if not (a.go or a.dry_run):
        return print("\nnothing was run. --dry-run tries it without a sign-in, --go --login FOLDER starts it.")
    if a.go and (a.dry_run or not a.login):
        ap.error("--go needs --login FOLDER, and no --dry-run")
    login = check_login(os.path.abspath(os.path.expanduser(a.login))) if a.go else None
    a.out = os.path.abspath(a.out + ("-dry" if a.dry_run else ""))
    os.makedirs(os.path.join(a.out, "logs"), exist_ok=True)
    results = os.path.join(a.out, "results.jsonl")
    if a.dry_run and os.path.exists(results):
        os.remove(results)
    rows = [json.loads(l) for l in open(results, encoding="utf-8")] if os.path.exists(results) else []
    have = {(r["setup"], r["task"], r["rep"], r["model"], r["effort"]) for r in rows if r["ran"]}
    order = [c for c in order if (*c, a.model, a.effort) not in have]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that the clean-up below runs
    root, idle = tempfile.mkdtemp(prefix="grok-abc-"), 0
    try:
        if a.dry_run:
            srv = shared.Server(("127.0.0.1", 0), Fake)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            login = os.path.join(root, "login")
            os.makedirs(login)
            with open(os.path.join(login, "config.toml"), "w", encoding="utf-8") as f:
                f.write(f'[cli]\nauto_update = false\n[model."{a.model}"]\nmodel = "{a.model}"\nname = "stand-in"\n'
                        f'base_url = "http://127.0.0.1:{srv.server_address[1]}/v1"\nenv_key = "STAND_IN_KEY"\n')
        for c in order:  # one at a time: they share one sign-in, and wall times stay comparable
            r = one(a, root, login, *c)
            rows.append(r)
            with open(results, "a", encoding="utf-8") as f:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
            print(f"{r['task']:<9}{r['setup']:<15}round {r['rep']}  {('passed' if r['passed'] else 'FAILED') if r['ran'] else 'DID NOT RUN'}  "
                  f"{r['requests']} requests, {r['input_tokens']:,} in, {r['output_tokens']:,} out, {r['seconds']} s", flush=True)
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
