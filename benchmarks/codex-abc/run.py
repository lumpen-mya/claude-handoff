#!/usr/bin/env python3
"""Same tasks, same model, three setups of Codex: plain, the plugin at v0.6.1, the plugin with Codex support.

  run.py                        print the size of the comparison; nothing is run
  run.py --dry-run              go through everything against a stand-in server (no sign-in, no cost)
  run.py --go --login FOLDER    the real thing. FOLDER is a CODEX_HOME you signed in to:
                                mkdir -p FOLDER && CODEX_HOME=FOLDER codex -c 'cli_auth_credentials_store="file"' login
  run.py --report FILE          print the tables of a results file again

A run that was cut short goes on where it stopped: finished cells in <out>/results.jsonl are skipped.
"""
import argparse
import concurrent.futures as cf
import http.server
import json
import os
import re
import secrets
import shutil
import signal
import statistics
import subprocess
import sys
import tempfile
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import tasks

# setup -> git ref of the plugin (None: no plugin). "light" is extra: ask for it with --setups.
SETUPS = {"plain": None, "v0.6.1": "d979fbd", "codex-support": "HEAD", "light": "HEAD"}
LIGHT = 'web_search = "disabled"\n\n[agents]\nenabled = false\n'
FIRST = 16500  # tokens of a first request, about 66,700 characters / 4
FIELDS = ("input_tokens", "cached_input_tokens", "cache_write_input_tokens", "output_tokens")


# ---------- stand-in server for --dry-run
class Fake(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    scripts, seen, lock = {}, {}, threading.Lock()

    def log_message(self, *a):
        pass

    def reply(self, body, kind="application/json"):
        self.send_response(200)
        self.send_header("content-type", kind)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.reply(b'{"data":[],"models":[]}')

    def do_POST(self):
        raw, rid = self.rfile.read(int(self.headers.get("content-length", 0))), self.path.split("/")[1]
        if not self.path.endswith("/responses") or rid not in self.scripts:
            return self.reply(b"{}")
        with self.lock:
            sizes = self.seen.setdefault(rid, [])
            i, before = len(sizes), sizes[-1] if sizes else 0
            sizes.append(len(raw) // 4)
        step = self.scripts[rid][min(i, len(self.scripts[rid]) - 1)]
        if step.startswith("say:"):
            item = {"type": "message", "id": f"m{i}", "role": "assistant", "content": [{"type": "output_text", "text": step[4:], "annotations": []}]}
        else:
            js = "const r = await tools.exec_command({cmd: " + json.dumps(step) + "}); text(r);"
            item = {"type": "custom_tool_call", "id": f"t{i}", "call_id": f"c{i}", "name": "exec", "namespace": "functions", "status": "completed", "input": js}
        n = len(raw) // 4
        usage = {"input_tokens": n, "input_tokens_details": {"cached_tokens": min(before, n)}, "output_tokens": 50,
                 "output_tokens_details": {"reasoning_tokens": 0}, "total_tokens": n + 50}
        events = [{"type": "response.created", "response": {"id": f"r{i}"}}, {"type": "response.output_item.done", "output_index": 0, "item": item},
                  {"type": "response.completed", "response": {"id": f"r{i}", "usage": usage}}]
        self.reply("".join(f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events).encode(), "text/event-stream")


class Server(http.server.ThreadingHTTPServer):
    def handle_error(self, *a):  # Codex drops connections when it exits
        pass


def fake_steps(task, rep):
    """What the stand-in "model" does: look, repair with the reference answer, look again. It leaves `quiet`
    undone in the second round, so that the grader is seen failing something."""
    put = lambda path, text: f"cat > {path} <<'EOF_FILE'\n{text}EOF_FILE"
    if task == "suite":
        return ["python3 check.py"] + [put(f"pkg/{n}.py", tasks.SOLUTIONS[n]) for n in tasks.BUGS] + ["python3 check.py", "say:done"]
    if task == "build":
        return ["python3 build.py", put("rules.txt", tasks.rules(True)), "python3 build.py", "say:done"]
    if task == "modules":
        return [s for n in tasks.SOLUTIONS for s in (put(f"pkg/{n}.py", tasks.SOLUTIONS[n]), f"python3 check.py {n}")] + ["python3 check.py", "say:done"]
    return ["say:nothing to do"] if rep == 2 else [put("wordcount.py", tasks.QUIET + tasks.QUIET_FIX), "say:done"]


# ---------- setups
def codex(a, home, args, **kw):
    env = {k: v for k, v in os.environ.items() if k not in ("OPENAI_API_KEY", "CODEX_API_KEY", "CODEX_ACCESS_TOKEN", "PLUGIN_ROOT")}
    env.update(CODEX_HOME=home, HOME=os.path.join(home, "user"), SHELL="/bin/zsh" if os.path.exists("/bin/zsh") else "/bin/bash", **kw.pop("env", {}))
    return subprocess.Popen([a.codex] + args, env=env, stdin=subprocess.DEVNULL, text=True, start_new_session=True, **kw)


def templates(a, root):
    """One home per setup with the plugin installed and no sign-in in it; every run starts from a copy."""
    out = {}
    for name in a.setups:
        home = os.path.join(root, "template-" + name)
        os.makedirs(os.path.join(home, "user"))
        out[name] = home
        ref = SETUPS[name]
        if ref:
            src = os.path.join(root, "source-" + name)
            os.makedirs(src)
            tar = subprocess.run(["git", "-C", a.repo, "archive", ref, ".claude-plugin", "plugins"], capture_output=True, check=True).stdout
            subprocess.run(["tar", "x", "-C", src], input=tar, check=True)
            for args in (["plugin", "marketplace", "add", src], ["plugin", "add", "save-my-tokens@claude-handoff"]):
                p = codex(a, home, args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
                text = p.communicate()[0]
                if p.returncode:
                    sys.exit(f"{name}: codex {' '.join(args[:3])} failed: {text[-300:]}")
        if name == "light":
            with open(os.path.join(home, "config.toml"), "a", encoding="utf-8") as f:
                f.write("\n" + LIGHT)
    return out


def check_login(folder):
    path = os.path.join(folder, "auth.json")
    if not os.path.isfile(path):
        sys.exit(f"no sign-in found in {folder}. Sign in with:\n  CODEX_HOME={folder} codex -c 'cli_auth_credentials_store=\"file\"' login")
    stamp = json.load(open(path, encoding="utf-8")).get("last_refresh")  # the only field that is looked at
    if stamp:
        age = (time.time() - time.mktime(time.strptime(stamp[:19], "%Y-%m-%dT%H:%M:%S")) + time.timezone) / 86400
        if age > 5:  # Codex renews an old sign-in by itself; done in a throwaway copy, that could end the original
            sys.exit("this sign-in is more than 5 days old: sign in again to that folder first")
    return path


def wipe(home):
    """The copied sign-in first, then the rest. Codex may still be writing its last files."""
    for _ in range(20):
        try:
            os.remove(os.path.join(home, "auth.json"))
        except OSError:
            pass
        shutil.rmtree(home, ignore_errors=True)
        if not os.path.exists(home):
            return True
        time.sleep(0.25)
    return False


# ---------- one run
def usage(home):
    """Every request of the run, subagents included, as Codex wrote them to its session files."""
    total, ids, folds = dict.fromkeys(FIELDS, 0), set(), 0
    for folder, _, files in os.walk(os.path.join(home, "sessions")):
        for name in files:
            for line in open(os.path.join(folder, name), encoding="utf-8", errors="replace"):
                if '"token_usage_record"' in line:
                    p = json.loads(line).get("payload") or {}
                    key = (p.get("thread_id"), p.get("response_id"))
                    if p.get("usage") and key not in ids:
                        ids.add(key)
                        for f in FIELDS:
                            total[f] += p["usage"].get(f) or 0
                elif '"custom_tool_call_output"' in line or '"function_call_output"' in line:
                    folds += len(re.findall(r"lines folded.{0,80}full output:", line))
    return {"requests": len(ids), **total, "folded_outputs": folds}


def one(a, homes, root, login, url, setup, task, rep):
    rid = secrets.token_hex(6)  # folders carry this, not the setup
    home, work, tmp = (os.path.join(root, k + rid) for k in ("h-", "w-", "t-"))
    row = {"id": rid, "setup": setup, "task": task, "rep": rep, "model": a.model, "effort": a.effort, "dry_run": a.dry_run}
    shutil.copytree(homes[setup], home, symlinks=True)
    os.makedirs(work)
    os.makedirs(tmp)
    tasks.TASKS[task][0](work)
    args = ["exec", "--json", "--skip-git-repo-check", "--dangerously-bypass-hook-trust", "-s", "workspace-write", "-C", work, "-m", a.model,
            "-c", f'model_reasoning_effort="{a.effort}"', "-c", 'approval_policy="never"', "-c", 'cli_auth_credentials_store="file"']
    env = {"TMPDIR": tmp}
    p, start = None, time.time()
    try:
        if a.dry_run:
            Fake.scripts[rid] = fake_steps(task, rep)
            env["CODEX_API_KEY"] = "stand-in"
            args += ["-c", f'openai_base_url="{url}/{rid}/v1"', "-c", f'chatgpt_base_url="{url}/{rid}/"', "--disable", "enable_request_compression"]
        else:
            fd = os.open(os.path.join(home, "auth.json"), os.O_WRONLY | os.O_CREAT, 0o600)
            with os.fdopen(fd, "wb") as f, open(login, "rb") as g:
                f.write(g.read())
        with open(os.path.join(a.out, "logs", rid + ".jsonl"), "w") as log, open(os.path.join(a.out, "logs", rid + ".err"), "w") as err:
            p = codex(a, home, args + [tasks.TASKS[task][1]], env=env, stdout=log, stderr=err)
            try:
                row["exit"] = p.wait(timeout=a.timeout)
            except subprocess.TimeoutExpired:
                row["exit"] = "timeout"
        row["seconds"] = round(time.time() - start, 1)
        row.update(usage(home))
    finally:
        if p:
            try:
                os.killpg(p.pid, signal.SIGKILL)  # helpers it left behind
            except OSError:
                pass
        if not wipe(home):
            print(f"!! could not delete {home}: it may hold a copy of the sign-in, delete it by hand", file=sys.stderr)
    problem = []
    for line in open(os.path.join(a.out, "logs", rid + ".jsonl"), encoding="utf-8", errors="replace"):
        if line.startswith(('{"type":"turn.failed"', '{"type":"error"')):
            problem.append(line.strip())
    # No answer from the model at all (sign-in, usage limit, network) is not a failed task: it is repeated later.
    limit = any(re.search(r"usage limit|rate limit|quota|401|unauthorized|sign in|log ?in again", x, re.I) for x in problem)
    row["ran"] = row.get("requests", 0) > 0 and not limit
    if problem:
        row["problem"] = re.sub(r"[\w.+-]+@[\w.-]+", "<mail>", problem[-1])[:300]
    g = subprocess.run([sys.executable, os.path.join(HERE, "grade.py"), task, work], capture_output=True, text=True)
    row.update(json.loads(g.stdout) if g.returncode == 0 else {"passed": False, "why": "grader error: " + g.stderr[-200:]})
    shutil.rmtree(work, ignore_errors=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return row


# ---------- report
def report(rows):
    absent = [r for r in rows if not r["ran"]]
    rows = [r for r in rows if r["ran"]]
    if absent:
        print(f"\n{len(absent)} attempts got no answer from the model; they are not in the tables and are repeated on the next start")
    names = [s for s in SETUPS if any(r["setup"] == s for r in rows)]
    med = lambda rs, f: statistics.median(r[f] for r in rs) if rs else 0
    print(f"\n{'task':<9}{'setup':<15}{'passed':>8}{'requests':>10}{'input':>11}{'cached':>11}{'output':>9}{'seconds':>9}{'folded':>8}   (medians)")
    for t in [*tasks.TASKS, "all"]:
        for s in names:
            rs = [r for r in rows if r["setup"] == s and t in (r["task"], "all")]
            if rs:
                print(f"{t:<9}{s:<15}{sum(r['passed'] for r in rs):>5}/{len(rs):<2}{med(rs, 'requests'):>10.0f}{med(rs, 'input_tokens'):>11,.0f}"
                      f"{med(rs, 'cached_input_tokens'):>11,.0f}{med(rs, 'output_tokens'):>9,.0f}{med(rs, 'seconds'):>9.0f}{med(rs, 'folded_outputs'):>8.0f}")
    print("\ntotals, against plain in the same task and round:")
    cell = {(r["setup"], r["task"], r["rep"]): r for r in rows}
    for s in names[1:] if names[:1] == ["plain"] else []:
        both = [(cell[("plain", t, n)], r) for (x, t, n), r in cell.items() if x == s and ("plain", t, n) in cell]
        if both:
            for f in ("input_tokens", "output_tokens"):
                p, q = sum(x[f] for x, _ in both), sum(y[f] for _, y in both)
                print(f"  {s:<15}{f:<14}{p:>12,} -> {q:>12,}  ({100 * (q - p) / max(p, 1):+.1f}%, {len(both)} pairs)")
    failed = [r for r in rows if not r["passed"] or r["exit"] != 0]
    print("\nfailed or cut short:" if failed else f"\nno failed runs among {len(rows)}")
    for r in failed:
        print(f"  {r['task']:<9}{r['setup']:<15}round {r['rep']}  exit {r['exit']}  {r['why'][:110]}  {r.get('problem', '')[:120]}")


def plan(a):
    order, names = [], list(a.tasks)
    for rep in range(1, a.runs + 1):
        for i, t in enumerate(names):  # all setups of a task next to each other, starting with another one each time
            k = (rep - 1 + i) % len(a.setups)
            order += [(s, t, rep) for s in a.setups[k:] + a.setups[:k]]
    per = {t: sum(FIRST + j * tasks.TASKS[t][3] for j in range(tasks.TASKS[t][2])) for t in names}
    total = sum(per[t] for _, t, _ in order)
    print(f"{len(order)} runs = {len(names)} tasks x {len(a.setups)} setups ({', '.join(a.setups)}) x {a.runs} rounds, {a.model}, effort {a.effort}")
    print("rough input tokens per run: " + ", ".join(f"{t} {v / 1000:,.0f}K" for t, v in per.items()))
    print(f"rough total: {total / 1e6:.1f}M input tokens (could be half or double; most of it is re-read from the cache), "
          f"{len(order) * 6 / 1000:.1f}M output tokens or so")
    return order


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--go", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--report", metavar="FILE")
    ap.add_argument("--login", metavar="FOLDER")
    ap.add_argument("--codex", default=shutil.which("codex") or "codex", help="the codex command")
    ap.add_argument("--repo", default=os.path.dirname(os.path.dirname(HERE)), help="a clone of claude-handoff that has the compared versions")
    ap.add_argument("--out", default="codex-abc-results")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--setups", default="plain,v0.6.1,codex-support", help="any of: " + ", ".join(SETUPS))
    ap.add_argument("--tasks", default=",".join(tasks.TASKS))
    ap.add_argument("--model", default="gpt-6.2-sol")
    ap.add_argument("--effort", default="medium")
    ap.add_argument("--jobs", type=int, default=1, help="runs at the same time; wall times are only comparable with 1")
    ap.add_argument("--timeout", type=int, default=1200, help="seconds per run")
    a = ap.parse_args()
    if a.report:
        return report([json.loads(l) for l in open(a.report, encoding="utf-8")])
    a.setups, a.tasks = a.setups.split(","), a.tasks.split(",")
    if set(a.setups) - set(SETUPS) or set(a.tasks) - set(tasks.TASKS):
        ap.error("unknown setup or task")
    order = plan(a)
    if not (a.go or a.dry_run):
        return print("\nnothing was run. --dry-run tries it without a sign-in, --go --login FOLDER starts it.")
    if a.go and a.dry_run:
        ap.error("--go or --dry-run, not both")
    login = None
    if a.go:
        if not a.login:
            ap.error("--go needs --login FOLDER")
        login = check_login(os.path.abspath(os.path.expanduser(a.login)))
    a.out = os.path.abspath(a.out + ("-dry" if a.dry_run else ""))
    os.makedirs(os.path.join(a.out, "logs"), exist_ok=True)
    results = os.path.join(a.out, "results.jsonl")
    if a.dry_run and os.path.exists(results):
        os.remove(results)
    rows = [json.loads(l) for l in open(results, encoding="utf-8")] if os.path.exists(results) else []
    have = {(r["setup"], r["task"], r["rep"]) for r in rows if r["ran"]}
    order = [c for c in order if c not in have]
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(1))  # so that the clean-up below runs
    srv = Server(("127.0.0.1", 0), Fake) if a.dry_run else None
    if srv:
        threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}" if srv else ""
    root = tempfile.mkdtemp(prefix="codex-abc-")
    lock, idle = threading.Lock(), [0]
    try:
        homes = templates(a, root)

        def cell(c):
            if idle[0] >= 2:
                return
            r = one(a, homes, root, login, url, *c)
            with lock:
                idle[0] = 0 if r["ran"] else idle[0] + 1
                rows.append(r)
                with open(results, "a", encoding="utf-8") as f:
                    f.write(json.dumps(r, ensure_ascii=False) + "\n")
                print(f"{r['task']:<9}{r['setup']:<15}round {r['rep']}  {('passed' if r['passed'] else 'FAILED') if r['ran'] else 'DID NOT RUN'}  "
                      f"{r.get('requests', 0)} requests, {r.get('input_tokens', 0):,} in, {r.get('output_tokens', 0):,} out, {r['seconds']} s", flush=True)
        with cf.ThreadPoolExecutor(a.jobs) as ex:
            list(ex.map(cell, order))
    finally:
        shutil.rmtree(root, ignore_errors=True)
    if idle[0] >= 2:
        print("\nstopped: two runs in a row got no answer from the model (sign-in, usage limit or network). Start the same command again to go on.")
        print(next((r["problem"] for r in rows[::-1] if r.get("problem")), ""))
    report(rows)
    print(f"\nrows: {results}")


if __name__ == "__main__":
    main()
