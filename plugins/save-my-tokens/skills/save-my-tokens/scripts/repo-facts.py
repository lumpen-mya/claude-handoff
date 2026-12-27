#!/usr/bin/env python3
"""Repo facts: a short list of facts confirmed in this repository, shown at session start.

Same idea as TokenEconomizer's micro-skills (a fresh session should not rediscover the build
command, the test quirk or the dead end again), without its model calls. A fact is shown only
once REPO_FACTS_CONFIRM (default 3) different sessions found it, and dropped when a later session
contradicts it, so one task's guess never rides along in every later session:
  - Claude adds a candidate at a task boundary (`add`); the same fact (same `backticked` key, or
    the same text) added in 3 sessions is confirmed. `rule:` lines (a rule the user set) are
    confirmed at once.
  - The PostToolUse/PostToolUseFailure Bash hook (`--tool`) learns from failures that repeat across
    sessions (a command or Python module that is not there) and drops a confirmed fact that a
    later command contradicts (an `avoid:` command that now runs, a `cmd:` command not found).

  python3 -I repo-facts.py --session-start      SessionStart hook: inject the facts (additionalContext)
  python3 -I repo-facts.py add "<fact>" [--cwd DIR]   add a candidate (confirmed after 3 sessions)
  python3 -I repo-facts.py --tool               PostToolUse(+Failure) Bash hook: learn / contradict
  python3 -I repo-facts.py show [--cwd DIR]     print the facts and the file path

File: ~/.claude/handoffs/facts/<repo>.md (outside the repo: no git noise, nothing committed).
<repo> = the git top-level directory's name plus a short hash of its path.
At most REPO_FACTS_LINES lines (default 30) and REPO_FACTS_CHARS chars (default 2000) are injected:
the newest lines win. Correct a fact by adding "Correction: …"; delete only with the user's OK.
REPO_FACTS=off disables injection. Any error → silent exit (fail-open).
"""
import hashlib
import json
import os
import re
import sys
import time

FACTS_DIR = os.path.expanduser("~/.claude/handoffs/facts")
MAX_LINES = int(os.environ.get("REPO_FACTS_LINES", "30"))
MAX_CHARS = int(os.environ.get("REPO_FACTS_CHARS", "2000"))
CONFIRM = int(os.environ.get("REPO_FACTS_CONFIRM", "3"))
NOT_FOUND = [
    (re.compile(r"(?:^|\n)(?:\S*sh: )?(?:line \d+: )?([\w.+-]+): (?:command )?not found"), "avoid: `{0}` is not installed here (command not found)"),
    (re.compile(r"command not found: ([\w.+-]+)"), "avoid: `{0}` is not installed here (command not found)"),
    (re.compile(r"No module named '?([\w.]+)'?"), "avoid: Python module `{0}` is not installed here"),
]
SECRET = re.compile(
    r"gh[pousr]_[A-Za-z0-9]{20,}|github_pat_\w{20,}|sk-(ant-|proj-)?[\w-]{20,}|AKIA[0-9A-Z]{16}"
    r"|xox[abprs]-[\w-]{10,}|AIza[\w-]{30,}|eyJ[\w-]{10,}\.[\w-]{10,}\.|BEGIN [A-Z ]*PRIVATE KEY"
    r"|://[^/\s:@]+:[^/\s@]+@"
    r"|(?i:pass(word|wd)?|secret|token|api[_-]?key|access[_-]?key|auth)\s*[=:]\s*['\"]?[^\s'\"<>]{8,}"
    r"|\b[A-Fa-f0-9]{40,}\b|\b[A-Za-z0-9+/_-]{48,}={0,2}")


def top(cwd):
    d = os.path.abspath(cwd or os.getcwd())
    while True:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        up = os.path.dirname(d)
        if up == d:
            return None
        d = up


def path_for(cwd):
    root = top(cwd)
    if not root:
        return None
    gitp = os.path.join(root, ".git")
    if os.path.isfile(gitp):
        try:
            m = re.search(r"gitdir:\s*(.+)", open(gitp).read())
            if m and "/worktrees/" in m.group(1):
                root = m.group(1).split("/.git/worktrees/")[0]
        except OSError:
            pass
    name = re.sub(r"[^\w.-]", "_", os.path.basename(root))[:40]
    return os.path.join(FACTS_DIR, f"{name}-{hashlib.sha1(root.encode()).hexdigest()[:8]}.md")


def facts(path):
    try:
        lines = [l.rstrip() for l in open(path, encoding="utf-8") if l.strip().startswith("- ")]
    except OSError:
        return []
    keep, size = [], 0
    lines = [l for l in lines if not SECRET.search(l)]
    for l in reversed(lines[-MAX_LINES:]):
        if size + len(l) + 1 > MAX_CHARS:
            break
        keep.append(l)
        size += len(l) + 1
    return list(reversed(keep))


def key(line):
    m = re.search(r"`([^`]+)`", line)
    body = m.group(1) if m else re.sub(r"^\w+:\s*", "", line)
    return line.split(":", 1)[0].lower() + ":" + re.sub(r"\W+", " ", body.lower()).strip()


def session_id(data=None):
    return ((data or {}).get("session_id") or os.environ.get("CLAUDE_CODE_SESSION_ID") or os.environ.get("GROK_SESSION_ID")
            or os.environ.get("ANTIGRAVITY_CONVERSATION_ID") or os.environ.get("CLAUDE_PID") or "?")


def pending_path(path):
    return path[:-3] + ".pending.json"


def candidate(path, line, sid, root):
    try:
        old = open(path, encoding="utf-8").read()
    except OSError:
        old = ""
    k = key(line)
    if any(key(re.sub(r" \(\d{4}-\d{2}-\d{2}\)$", "", l[2:])) == k for l in old.splitlines() if l.startswith("- ")):
        return CONFIRM
    pp = pending_path(path)
    try:
        pend = json.load(open(pp, encoding="utf-8"))
    except (OSError, ValueError):
        pend = {}
    c = pend.setdefault(k, {"line": line, "sessions": []})
    if sid not in c["sessions"]:
        c["sessions"].append(sid)
    n = len(c["sessions"])
    if n >= CONFIRM or line.startswith("rule:"):
        os.makedirs(FACTS_DIR, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            if not old:
                f.write(f"# Repo facts — {root}\n")
            f.write(f"- {c['line']} ({time.strftime('%Y-%m-%d')})\n")
        pend.pop(k, None)
        n = max(n, CONFIRM)
    os.makedirs(FACTS_DIR, exist_ok=True)
    with open(pp, "w", encoding="utf-8") as f:
        json.dump(dict(list(pend.items())[-200:]), f, indent=1, ensure_ascii=False)
    return n


def drop(path, test):
    try:
        lines = open(path, encoding="utf-8").read().splitlines(True)
    except OSError:
        return
    keep = [l for l in lines if not (l.startswith("- ") and test(l))]
    if len(keep) != len(lines):
        with open(path, "w", encoding="utf-8") as f:
            f.writelines(keep)


def tool_hook():
    if os.environ.get("REPO_FACTS", "on") == "off":
        return
    data = json.load(sys.stdin)
    path = path_for(data.get("cwd"))
    if not path:
        return
    cmd = str((data.get("tool_input") or {}).get("command") or "")
    cmd = re.sub(r"^\. .*?/codex-fold\.sh'?; ", "", cmd)  # Codex: what compact.py --pre put in front
    res = data.get("tool_response", data.get("error"))
    if isinstance(res, dict):
        text = "\n".join(str(res.get(f) or "") for f in ("stdout", "stderr", "error", "output_for_prompt"))
        failed = bool(res.get("interrupted")) or "error" in data
    else:
        text, failed = str(res or ""), "error" in data
    first = re.findall(r"(?:^|&&|\|\||;|\|)\s*(?:\w+=\S+\s+)*([\w./+-]+)", cmd)
    first = {os.path.basename(w) for w in first}
    missing = set()
    for rx, tpl in NOT_FOUND:
        for m in rx.finditer(text[-4000:]):
            name = m.group(1)
            if tpl.startswith("avoid: Python") or name in first:
                missing.add(name)
                candidate(path, tpl.format(name), session_id(data), top(data.get("cwd")))
    if not failed:
        ran = first - missing
        drop(path, lambda l: l.startswith("- avoid:") and "not installed" in l
             and any(f"`{w}`" in l for w in ran) and "Python module" not in l)
    if missing:
        drop(path, lambda l: l.startswith("- cmd:") and any(re.search(r"`%s\b" % re.escape(w), l) for w in missing))
    if "GROK_PLUGIN_ROOT" in os.environ:  # Grok drops what SessionStart hooks say: tell it with the first command
        mark = os.path.join(os.environ.get("TMPDIR") or "/tmp", "smt-facts-" + re.sub(r"[^\w-]", "_", session_id(data)))
        if not os.path.exists(mark):
            open(mark, "w").close()
            inject(path, "PostToolUse")


def session_start():
    if os.environ.get("REPO_FACTS", "on") == "off":
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        data = {}
    inject(path_for(data.get("cwd")), "SessionStart")


def inject(path, event):
    got = facts(path) if path else []
    if not got:
        return
    ctx = ("이 저장소에서 이전 세션들이 확인한 사실(save-my-tokens repo facts, " + path + "). "
           "다시 찾지 말고 그대로 쓰되, 실행 결과가 다르면 그 줄에 'Correction:'을 덧붙여 고친다:\n"
           + "\n".join(got))
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event,
                                             "additionalContext": ctx}}, ensure_ascii=False))


def cli(argv):
    cwd = None
    if "--cwd" in argv:
        i = argv.index("--cwd")
        cwd = argv[i + 1]
        argv = argv[:i] + argv[i + 2:]
    path = path_for(cwd)
    if not path:
        print("not inside a git repository", file=sys.stderr)
        return 1
    if argv[:1] == ["show"]:
        print(path)
        print("\n".join(facts(path)) or "(no facts yet)")
        return 0
    if argv[:1] == ["add"] and len(argv) > 1:
        line = re.sub(r"\s+", " ", " ".join(argv[1:])).strip()
        line = re.sub(r"^- +", "", line)
        if not line:
            return 1
        kinds = [k for k in os.environ.get("REPO_FACTS_KINDS", "cmd,env,avoid,rule").split(",") if k]
        if kinds and not re.match(r"(%s):\s" % "|".join(map(re.escape, kinds)), line):
            print("refused: start with one of " + ", ".join(k + ":" for k in kinds) + " — a command "
                  "that works, an environment quirk, a dead end, or a rule the user set. Not what "
                  "this task changed or fixed (that is the handoff note).", file=sys.stderr)
            return 2
        if SECRET.search(line):
            print("refused: looks like a secret (token, key, password). Write where it lives, "
                  "not its value, e.g. 'gh token: from `gh auth token`'.", file=sys.stderr)
            return 2
        n = candidate(path, line, session_id(), top(cwd))
        if n >= CONFIRM:
            print("confirmed (shown from the next session):", path)
        else:
            print(f"candidate {n}/{CONFIRM}: shown once {CONFIRM} sessions found the same fact:", path)
        return 0
    print(__doc__.split("\n\n")[1])
    return 1


if __name__ == "__main__":
    if sys.argv[1:2] in (["--session-start"], ["--tool"]):
        try:
            session_start() if sys.argv[1] == "--session-start" else tool_hook()
        except Exception:
            pass
    else:
        sys.exit(cli(sys.argv[1:]))
