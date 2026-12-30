#!/usr/bin/env python3
"""The four tasks of ../codex-abc with Cursor's agent, with and without the plugin.

  CURSOR_API_KEY=... run.py [--runs 4] [--jobs 4] [--tasks quiet,suite] [--model gpt-6.2-sol-medium] [--out DIR]
  run.py --report FILE     print the table of a results file again

Costs real usage. Every run gets an empty home and task folder, so your own Cursor settings take no part.
Finished runs in <out>/results.jsonl are skipped."""
import argparse
import concurrent.futures
import json
import os
import shutil
import signal
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CODEX = os.path.join(os.path.dirname(HERE), "codex-abc")
PLUGIN = os.path.join(os.path.dirname(os.path.dirname(HERE)), "plugins", "save-my-tokens")
sys.path.insert(0, CODEX)
sys.dont_write_bytecode = True
import tasks

DROP = ("CLAUDE", "CODEX", "GROK", "CURSOR", "PLUGIN", "HANDOFF", "OPENAI", "XAI")
PRICE = {"new": 2, "write": 2.5, "cached": 0.1, "out": 10}  # GPT-6.2 Sol, $ per million; cache write assumed 1.25 x input


def cost(r):
    return sum(r[k] * v for k, v in PRICE.items()) / 1e6


def one(a, setup, task, rep):
    base = os.path.realpath(tempfile.mkdtemp(prefix="cursor-abc-"))
    work, home, key = os.path.join(base, "work"), os.path.join(base, "home"), os.environ["CURSOR_API_KEY"]
    os.makedirs(work)
    os.makedirs(home)
    try:
        tasks.TASKS[task][0](work)
        subprocess.run(["git", "init", "-q", work], check=True)
        env = {k: v for k, v in os.environ.items() if not k.startswith(DROP)}
        env.update(HOME=home, CURSOR_API_KEY=key)
        args = [a.agent, "-p", "--force", "--trust", "--sandbox", "enabled", "--model", a.model, "--output-format", "stream-json"]
        if setup == "plugin":
            shutil.copytree(PLUGIN, os.path.join(base, "plugin"), ignore=shutil.ignore_patterns("__pycache__"))
            args += ["--plugin-dir", os.path.join(base, "plugin")]
        start = time.time()
        p = subprocess.Popen(args + [tasks.TASKS[task][1]], cwd=work, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                             stderr=subprocess.PIPE, text=True, errors="replace", start_new_session=True)
        try:
            out, err = p.communicate(timeout=1200)
            code = p.returncode
        except subprocess.TimeoutExpired:
            os.killpg(p.pid, signal.SIGKILL)
            (out, err), code = p.communicate(), "timeout"
        rows = []
        for line in out.splitlines():
            try:
                rows.append(json.loads(line))
            except ValueError:
                pass
        use = next((r.get("usage") or {} for r in rows if r.get("type") == "result"), {})
        done = [json.dumps(r) for r in rows if r.get("type") == "tool_call" and r.get("subtype") == "completed"]
        row = {"setup": setup, "task": task, "rep": rep, "model": a.model, "exit": code, "seconds": round(time.time() - start, 1),
               "new": use.get("inputTokens", 0), "write": use.get("cacheWriteTokens", 0), "cached": use.get("cacheReadTokens", 0),
               "out": use.get("outputTokens", 0), "steps": len({r["model_call_id"] for r in rows if r.get("model_call_id")}),
               "folded": sum("smt-fold" in d and "full output" in d for d in done)}
        row["input"] = row["new"] + row["write"] + row["cached"]
        row["ran"] = code == "timeout" or row["input"] > 0
        if not row["ran"]:
            row["problem"] = (err or out).replace(key, "***")[-300:]
        g = subprocess.run([sys.executable, os.path.join(CODEX, "grade.py"), task, work], capture_output=True, text=True)
        row.update(json.loads(g.stdout) if g.returncode == 0 else {"passed": False, "why": "grader error"})
        return row
    finally:
        shutil.rmtree(base, ignore_errors=True)


def report(rows):
    rows = [r for r in rows if r["ran"]]
    names = [t for t in tasks.TASKS if any(r["task"] == t for r in rows)]
    print("means per run: input tokens, new input (cache writes included), output, estimated $")
    for group in [[t] for t in names] + [names]:
        for setup in sorted({r["setup"] for r in rows}):
            x = [r for r in rows if r["setup"] == setup and r["task"] in group]
            if x:
                mean = lambda f: sum(map(f, x)) / len(x)
                print(f"{group[0] if len(group) == 1 else 'all':<9}{setup:<24}{sum(r['passed'] for r in x)}/{len(x)} passed "
                      f"{mean(lambda r: r['input']):>10,.0f}{mean(lambda r: r['new'] + r['write']):>9,.0f}{mean(lambda r: r['out']):>7,.0f}  ${mean(cost):.4f}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--runs", type=int, default=4)
    ap.add_argument("--jobs", type=int, default=4, help="runs at the same time")
    ap.add_argument("--tasks", default=",".join(tasks.TASKS))
    ap.add_argument("--setups", default="plain,plugin")
    ap.add_argument("--model", default="gpt-6.2-sol-medium")
    ap.add_argument("--out", default="cursor-abc-results")
    ap.add_argument("--report", metavar="FILE")
    a = ap.parse_args()
    if a.report:
        return report([json.loads(l) for l in open(a.report, encoding="utf-8")])
    a.agent = os.path.realpath(shutil.which("cursor-agent") or ap.error("cursor-agent not found"))
    if not os.environ.get("CURSOR_API_KEY"):
        ap.error("set CURSOR_API_KEY")
    os.makedirs(a.out, exist_ok=True)
    path = os.path.join(a.out, "results.jsonl")
    rows = [json.loads(l) for l in open(path, encoding="utf-8")] if os.path.exists(path) else []
    have = {(r["setup"], r["task"], r["rep"], r["model"]) for r in rows if r["ran"]}
    todo = [(s, t, n) for n in range(1, a.runs + 1) for t in a.tasks.split(",") for s in a.setups.split(",") if (s, t, n, a.model) not in have]
    with concurrent.futures.ThreadPoolExecutor(a.jobs) as pool:
        for f in concurrent.futures.as_completed([pool.submit(one, a, *c) for c in todo]):
            rows.append(f.result())
            with open(path, "a", encoding="utf-8") as out:
                out.write(json.dumps(rows[-1]) + "\n")
    report(rows)


if __name__ == "__main__":
    main()
