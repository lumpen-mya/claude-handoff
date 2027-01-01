"""Arm T: Microsoft's TokenEconomizer with its defaults, in a repository already in daily use, like arm C.

  python3 te.py warm     its own rules form the deny list over 15 tiny sessions in a home of their own -> DENY

The list is then put into each work folder with its own command (`te toolprune apply <tool>...`), because the folders are
rebuilt. Its own model calls (the loop guard's judge) are not in claude's result JSON: `overhead` reads them from its ledger.
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time

SRC = os.environ.get("TE_SRC", os.path.expanduser("~/te-src"))
DENY = SRC + "-deny2.json"
PYTHON = os.environ.get("TE_PY", "/usr/bin/python3")
# On a user's computer a plugin's hook can start a signed-in `claude`. Claude Code takes the sign-in out of the environment of
# hooks and Bash, so the plugin's Python takes it from the session that started it (the nearest parent process that has it,
# which also works inside bwrap): on no disk and in no environment the agent sees.
BASH_ENV = 'unset CLAUDE_CODE_OAUTH_TOKEN BASH_ENV\n'


def python(h):
    p = h + "/te-python"
    with open(p + ".tmp", "w") as f:
        f.write(f'''#!/bin/sh
p=$PPID
while [ -z "$CLAUDE_CODE_OAUTH_TOKEN" ] && [ "${{p:-0}}" -gt 1 ]; do
  CLAUDE_CODE_OAUTH_TOKEN=$({{ tr '\\0' '\\n' < "/proc/$p/environ" | sed -n 's/^CLAUDE_CODE_OAUTH_TOKEN=//p'; }} 2>/dev/null)
  p=$(sed -n 's/^PPid:[^0-9]*//p' "/proc/$p/status" 2>/dev/null)
done
export CLAUDE_CODE_OAUTH_TOKEN
exec {PYTHON} "$@"
''')
    os.chmod(p + ".tmp", 0o755)
    os.replace(p + ".tmp", p)
    return p


def judge(e, cwd, prefix=()):
    """One call the way the judge makes it: its parent is signed in, its own environment is not."""
    q = subprocess.run([*prefix, "/bin/sh", "-c", 'env -u CLAUDE_CODE_OAUTH_TOKEN "$@"; exit $?', "sh", e["TE_PYTHON"], "-c",
                        "import sys; sys.path.insert(0, sys.argv[1]); from tokeneconomizer.plugin import sidecall; print(sidecall.claude_call('Reply with OK'))", SRC],
                       env=e, cwd=cwd, capture_output=True, text=True)
    print("judge call", q.stdout.strip()[:100], q.stderr[-200:])
    return q.stdout.startswith("('OK")


def te(e, cwd, *args):
    r = subprocess.run([SRC + "/plugin/scripts/te", "--host", "claude", *args], env=e, cwd=cwd, capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(f"te {args[:2]}: {r.stdout[-300:]} {r.stderr[-300:]}")
    return r.stdout


def install(e, cwd):
    """e: the arm's environment with the sign-in (the tool list is read from a session that is stopped before it asks the model)."""
    for c in (["marketplace", "add", SRC], ["install", "tokeneconomizer@tokeneconomizer"]):
        r = subprocess.run(["claude", "plugin", *c], env=e, cwd=cwd, capture_output=True, text=True)
        print("T", r.returncode, (r.stdout + r.stderr).strip()[-200:])
    print("T", te(e, cwd, "toolprune", "refresh-catalog").split(":")[0])


def deny_of(tree):
    try:
        with open(os.path.join(tree, ".claude", "settings.local.json")) as f:
            return json.load(f)["permissions"]["deny"]
    except (OSError, ValueError, KeyError):
        return []


def apply(e, tree):
    with open(DENY) as f:
        want = json.load(f)
    te(e, tree, "toolprune", "apply", *want)
    assert set(want) <= set(deny_of(tree)), "the deny list did not start"
    return deny_of(tree)


def settle(h, secs=45):
    """Wait for what the plugin left running in the background (reading the finished session, the judge)."""
    end = time.time() + secs
    while time.time() < end:
        busy = 0
        for p in filter(str.isdigit, os.listdir("/proc")):
            try:
                with open(f"/proc/{p}/cmdline", "rb") as f:
                    c = f.read()
                if SRC.encode() not in c or b"apply-pending" in c:
                    continue
                with open(f"/proc/{p}/environ", "rb") as f:
                    busy += f"HOME={h}".encode() in f.read().split(b"\0")
            except OSError:
                pass
        if not busy:
            return
        time.sleep(0.3)
    print("T background work still running after", secs, "s", flush=True)


def overhead(h):
    """What it spent on its own model calls so far, in Haiku fresh-input tokens, and how many calls there were."""
    n, t = 0, 0.0
    for f in glob.glob(h + "/.tokeneconomizer/repos/*/*/ledger.jsonl"):
        for line in open(f):
            r = json.loads(line)
            if r.get("kind") == "overhead":
                n, t = n + 1, t + sum(v for v in r["overhead"].values() if isinstance(v, (int, float)))
    return {"calls": n, "tokens": round(t, 1)}


def warm():
    w = SRC + "-warm"
    shutil.rmtree(w, ignore_errors=True)
    h, d = w + "/home", w + "/repo"
    os.makedirs(h + "/.claude")
    os.makedirs(h + "/tmp")
    os.makedirs(d)
    with open(h + "/bash_env", "w") as f:
        f.write(BASH_ENV)
    with open(w + "/python", "w") as f:  # does the sign-in reach its hooks?
        f.write(f'#!/bin/sh\necho "${{CLAUDE_PLUGIN_ROOT:+hook}}-${{CLAUDE_CODE_OAUTH_TOKEN:+own}}-" >> {w}/probe\nexec {python(h)} "$@"\n')
    os.chmod(w + "/python", 0o755)
    e = {"HOME": h, "CLAUDE_CONFIG_DIR": h + "/.claude", "PATH": os.path.dirname(shutil.which("claude")) + ":/usr/local/bin:/usr/bin:/bin", "SHELL": "/bin/bash", "LANG": "C.UTF-8", "TERM": "dumb",
         "USER": "bench", "TMPDIR": h + "/tmp", "DISABLE_AUTOUPDATER": "1", "BASH_ENV": h + "/bash_env", "TE_PYTHON": w + "/python", "TE_TOOLPRUNE_QUIET_MINUTES": "0"}
    t = os.path.expanduser("~/.bench-token")
    e["CLAUDE_CODE_OAUTH_TOKEN"] = open(t).read().strip() if os.path.exists(t) else os.environ["CLAUDE_CODE_OAUTH_TOKEN"]
    with open(d + "/count.sh", "w") as f:  # Bash must not see the sign-in
        f.write(f'wc -l a.txt; echo "bash-${{CLAUDE_CODE_OAUTH_TOKEN:+own}}" >> {h}/tmp/probe\n')
    with open(d + "/a.txt", "w") as f:
        f.write("one\ntwo\n")
    for c in (["init", "-q"], ["add", "-A"], ["-c", "user.name=b", "-c", "user.email=b@localhost", "commit", "-q", "-m", "x"]):
        subprocess.run(["git", "-C", d, *c], check=True, env=e)
    install(e, d)
    cost = 0
    for i in range(15):
        r = subprocess.run(["claude", "-p", f"Use each of these tools once, in this order, then say done: Read a.txt; Edit a.txt (change its first line to 'n{i}'); Write b{i}.txt with one word; Grep for 'two' (or grep in Bash if there is no Grep tool); "
                            "Glob *.txt (or ls in Bash if there is no Glob tool); Bash `sh count.sh`.", "--output-format", "json", "--model", "claude-haiku-5-5", "--strict-mcp-config", "--permission-mode", "acceptEdits",
                            "--allowedTools", "Bash,Read,Edit,Write,Grep,Glob"], cwd=d, env=e, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=300)
        j = json.loads(r.stdout)
        j = j[-1] if isinstance(j, list) else j
        assert not j.get("is_error"), str(j.get("result"))[:300]
        cost += j["total_cost_usd"]
        settle(h)
    u = j["modelUsage"]
    print("warm-up cost", round(cost, 3), "last", u)
    st = [json.load(open(f)) for f in glob.glob(h + "/.tokeneconomizer/repos/*/*/untool.json")][0]
    print("sessions", st["sessions"], "used", st["used_tools"], "catalog", st["catalog_tools"])
    deny = deny_of(d)
    print("deny", len(deny), deny)
    seen = {n: sorted(set(open(n).read().split())) for n in (w + "/probe", h + "/tmp/probe")}
    print("sign-in", seen)
    assert seen[h + "/tmp/probe"] == ["bash-"] and any(x.startswith("hook") for x in seen[w + "/probe"]), "sign-in"
    judged = judge(dict(e, TE_PYTHON=python(h)), d)
    log = h + "/.tokeneconomizer/errors.log"
    print("errors.log", open(log).read()[-500:] if os.path.exists(log) else "none")
    assert len(deny) > 3 and judged, "warm-up failed"
    with open(DENY, "w") as f:
        json.dump(deny, f)


if __name__ == "__main__" and sys.argv[1:] == ["warm"]:
    warm()
