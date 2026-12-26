#!/usr/bin/env python3
"""Tool diet: stop loading built-in tools this repository never uses.

Every loaded tool's definition is re-sent on every request. A tool that went unused in the
last TOOL_DIET_SESSIONS sessions (default 2) in this repository is denied from the NEXT session
on, through a bare-name `permissions.deny` rule, which removes it from the tool list (not just
refuses the call). Core tools (Bash, Read, Edit, Write, Grep, Glob, ...) are never denied.

Leave them out, add them back when needed: a tool given back with `restore` works at once, in the
same session, so the SessionStart hook tells the user and Claude what was left out and how. The
Skill tool re-sends the description of every skill, bundled ones included, so when it is cut the
installed skills are listed in a file (<repo>.skills.md) and Claude gets one line pointing there: it
looks the skill up, reads its SKILL.md and follows it. Typing /<skill> works either way. Giving
Agent back mid-session rewrites the prompt cache once.

  on | off             turn the diet on or off for this user. Off until turned on: until then the
                       hooks only record, and Claude asks the user whether to turn it on, in at most
                       2 new sessions where someone can answer (never in `claude -p`, the SDK or a
                       subagent). No answer: stays off, not asked again.
  --session-start      SessionStart hook: one line on what was left out and how to get it back
  --session-end        SessionEnd hook: record which tools this session used, then write the
                       deny list to <repo>/.claude/settings.local.json (TOOL_DIET_WRITE=off:
                       record only). Written after the session is over, so its own tool list does not
                       change midway; another session open in the same repository sees a change.
  apply <settings>     merge the current deny list into a settings file (and drop rules this
                       script added earlier that no longer apply)
  show                 print the usage record and the deny list
  --root <folder>      act on that folder instead of the current one (before show/apply/restore)
  restore [Tool ...]   give tools back (all if none named); a tool given back is never denied
                       again in this repository (TOOL_DIET=off stops the whole thing)

State: ~/.claude/handoffs/tools/<repo>.json (outside the repo). <repo> is the git repository, or, outside
git, the nearest folder with a .claude directory (never the home folder).
"""
import hashlib
import json
import os
import re
import shlex
import subprocess
import sys
import time

STATE_DIR = os.path.expanduser("~/.claude/handoffs/tools")
SWITCH = os.path.join(STATE_DIR, "switch")
SESSIONS = int(os.environ.get("TOOL_DIET_SESSIONS", "2"))
ASKS = 2
PROTECTED = {"Bash", "Read", "Edit", "Write", "MultiEdit", "Grep", "Glob", "LS",
             "ToolSearch"}
OPTIONAL = {
    "Task", "Agent", "Workflow", "TaskStop", "TaskCreate", "TaskUpdate", "TaskList", "TaskGet",
    "TodoWrite", "SendMessage", "ListAgents", "CronCreate", "CronDelete", "CronList",
    "ScheduleWakeup", "RemoteTrigger", "Monitor", "EnterWorktree", "ExitWorktree",
    "NotebookEdit", "ReportFindings", "WebFetch", "WebSearch", "Skill",
}


def top(cwd):
    root = git_top(cwd)
    if root:
        return root
    d, home = os.path.realpath(cwd or "."), os.path.realpath(os.path.expanduser("~"))
    while d != home and d != os.path.dirname(d):
        if os.path.isdir(os.path.join(d, ".claude")):
            return d
        d = os.path.dirname(d)
    return None


def git_top(cwd):
    try:
        r = subprocess.run(["git", "-C", cwd or ".", "rev-parse", "--path-format=absolute",
                            "--git-common-dir"], capture_output=True, text=True, timeout=10)
    except Exception:
        return None
    if r.returncode != 0:
        return None
    d = r.stdout.strip()
    return os.path.dirname(d) if d.endswith("/.git") else d


def state_path(root):
    name = re.sub(r"[^\w.-]", "_", os.path.basename(root))[:40]
    return os.path.join(STATE_DIR, f"{name}-{hashlib.sha1(root.encode()).hexdigest()[:8]}.json")


def load(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {"sessions": [], "added": []}


def used_tools(transcript):
    used = set()
    try:
        for line in open(transcript, encoding="utf-8"):
            if '"tool_use"' not in line:
                continue
            try:
                e = json.loads(line)
            except ValueError:
                continue
            for c in (e.get("message") or {}).get("content") or []:
                if isinstance(c, dict) and c.get("type") == "tool_use":
                    used.add(c.get("name", ""))
    except OSError:
        pass
    return used


def deny_list(st):
    recent = [s for s in st["sessions"] if s["used"]][-SESSIONS:]
    if len(recent) < SESSIONS:
        return []
    used = set().union(*(set(s["used"]) for s in recent))
    return sorted(OPTIONAL - used - PROTECTED - set(st.get("kept", [])))


def apply(settings_path, st, want=None):
    want = deny_list(st) if want is None else want
    try:
        cfg = json.load(open(settings_path, encoding="utf-8"))
    except (OSError, ValueError):
        cfg = {}
    perms = cfg.setdefault("permissions", {})
    ours = set(st.get("added", []))
    deny = [r for r in perms.get("deny", []) if r not in ours]
    deny += [t for t in want if t not in deny]
    perms["deny"] = deny
    os.makedirs(os.path.dirname(settings_path) or ".", exist_ok=True)
    with open(settings_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    st["added"] = want
    return want


def switch():
    env = os.environ.get("TOOL_DIET")
    if env in ("on", "off"):
        return env
    try:
        return open(SWITCH, encoding="utf-8").read().strip()
    except OSError:
        return ""


def frontmatter(path):
    out, key = {}, None
    with open(path, encoding="utf-8") as f:
        if f.readline().strip() != "---":
            return out
        for line in f:
            if line.strip() == "---":
                break
            m = re.match(r"([\w-]+):\s*(.*)", line)
            if m:
                key = m.group(1)
                out[key] = "" if re.fullmatch(r"[>|][+-]?", m.group(2).strip()) else m.group(2).strip()
            elif key and line[:1].isspace():
                out[key] = (out[key] + " " + line.strip()).strip()
    return {k: v.strip("\"'") for k, v in out.items()}


def skill_files(root):
    home = os.path.expanduser("~/.claude")
    dirs = [("", os.path.join(root, ".claude", "skills")), ("", os.path.join(home, "skills"))]
    try:
        on = {}
        for p in (os.path.join(home, "settings.json"), os.path.join(root, ".claude", "settings.json"),
                  os.path.join(root, ".claude", "settings.local.json")):
            if os.path.exists(p):
                on.update(json.load(open(p, encoding="utf-8")).get("enabledPlugins") or {})
        inst = json.load(open(os.path.join(home, "plugins", "installed_plugins.json"), encoding="utf-8"))
        for name, entries in inst.get("plugins", {}).items():
            if on.get(name):
                for e in entries if isinstance(entries, list) else [entries]:
                    dirs.append((name.split("@")[0] + ":", os.path.join(e["installPath"], "skills")))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        pass
    for prefix, d in dirs:
        for sub in sorted(os.listdir(d)) if os.path.isdir(d) else []:
            f = os.path.join(d, sub, "SKILL.md")
            if os.path.isfile(f):
                yield prefix + sub, f


def skill_list(root, path):
    lines, seen = [], []
    for name, f in skill_files(root):
        try:
            fm = frontmatter(f)
        except (OSError, UnicodeDecodeError):
            continue
        if name in seen or fm.get("disable-model-invocation") == "true":
            continue
        seen.append(name)
        desc = fm.get("description", "")
        if name.split(":")[-1] == "save-my-tokens":
            desc = "Only when asked to hand off, compact, save tokens or start a fresh session."
        lines.append(f"- {name}: {desc[:300]} -> {f}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.writelines(lines)
    return seen


def may_ask(data):
    # Claude Code sets CLAUDE_CODE_SESSION_ATTENDED for hooks: 1 with a person at the session, 0 for
    # `claude -p` and the SDK. CLAUDE_CODE_ENTRYPOINT is inherited by nested runs, so it cannot tell.
    # Not set (older versions): do not ask.
    return (data.get("source") == "startup" and not data.get("agent_id")
            and os.environ.get("CLAUDE_CODE_SESSION_ATTENDED") == "1"
            and os.environ.get("TOOL_DIET_WRITE", "on") != "off" and not os.path.exists(SWITCH))


def take_ask():
    os.makedirs(STATE_DIR, exist_ok=True)
    for n in range(1, ASKS + 1):
        try:
            open(f"{SWITCH}.ask{n}", "x").close()  # one file per ask: parallel starts cannot exceed ASKS
            return True
        except FileExistsError:
            pass
    return False


def session_start():
    data = json.load(sys.stdin)
    root = top(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd"))
    if not root or switch() == "off":
        return
    st = load(state_path(root))
    me = "python3 -I " + shlex.quote(os.path.abspath(__file__))
    if switch() == "on":
        out = st.get("added", [])
        if not out:
            return
        note = ""
        if "Skill" in out:
            listing = state_path(root)[:-5] + ".skills.md"
            names = skill_list(root, listing)
            if names:
                note = (f"Installed skills: {', '.join(names)}. When a request matches one of these names, look it up "
                        f"in {listing} (when to use it -> its file), read that file and follow it before answering. "
                        "Otherwise do not open the list.\n")
        note += (f"Need a missing tool? Run `{me} --root {shlex.quote(root)} restore <Tool>`, then call it directly in the next step and "
                 f"tell the user. Left out: {', '.join(out)}.")
        msg = f"도구 정리: 안 쓰는 도구 {len(out)}개를 뺐습니다. 필요하면 Claude에게 도구 이름을 말해 되살리세요."
        print(json.dumps({"systemMessage": msg, "hookSpecificOutput": {
            "hookEventName": "SessionStart", "additionalContext": note}}, ensure_ascii=False))
        return
    if may_ask(data) and take_ask():
        note = ("save-my-tokens: finish the user's request first. Then end that reply with one short question, in the "
                "user's language: turn on the tool diet? Say what it does (starts sessions without the built-in tools "
                "this repository has not used recently; a tool comes back the moment it is needed), what was measured "
                "(Sonnet 5.5, vs. no plugin: about 32-39% fewer tokens, 13-27% lower cost) and that it can be undone. "
                f"Yes: run `{me} on`. No: run `{me} off`. No clear answer: run neither. Never turn it on without an "
                "explicit yes.")
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "SessionStart", "additionalContext": note}}, ensure_ascii=False))
        return
    could = deny_list(st)
    if could and not os.path.exists(SWITCH + ".asked") and not os.path.exists(SWITCH + ".ask1"):
        open(SWITCH + ".asked", "w").close()
        print(json.dumps({"systemMessage": f"도구 정리: 이 저장소에서 안 쓰는 도구 {len(could)}개를 빼면 토큰을 "
                          f"아낄 수 있습니다. 켜기: {me} on (지금은 꺼짐)"}, ensure_ascii=False))


def exclude(root):
    p = os.path.join(root, ".git", "info", "exclude")
    rule = ".claude/settings.local.json"
    try:
        if rule not in open(p, encoding="utf-8").read().split():
            with open(p, "a", encoding="utf-8") as f:
                f.write(f"\n{rule}\n")
    except OSError:
        pass


def save(path, st):
    os.makedirs(STATE_DIR, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(st, f, indent=1)


def session_end():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    root = top(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd"))
    if not root:
        return
    path = state_path(root)
    st = load(path)
    if switch() == "off":
        if st.get("added"):
            apply(os.path.join(root, ".claude", "settings.local.json"), st, [])
            save(path, st)
        return
    sid = data.get("session_id", "")
    if any(s.get("id") == sid for s in st["sessions"]):
        return
    used = used_tools(data.get("transcript_path", ""))
    if used:
        st["sessions"] = (st["sessions"] + [{"id": sid, "used": sorted(used)}])[-20:]
    if switch() == "on" and os.environ.get("TOOL_DIET_WRITE", "on") != "off":
        apply(os.path.join(root, ".claude", "settings.local.json"), st)
        exclude(root)
    save(path, st)


def main(argv):
    if argv[:1] == ["--session-end"]:
        session_end()
        return 0
    if argv[:1] == ["--session-start"]:
        try:
            session_start()
        except Exception:
            pass
        return 0
    if argv[:1] in (["on"], ["off"]):
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(SWITCH, "w", encoding="utf-8") as f:
            f.write(argv[0])
        print(f"tool diet {argv[0]}" + ("" if argv[0] == "on" else
              " (each repository gets its tools back when its next session ends, or now with `restore`)"))
        return 0
    start = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if argv[:1] == ["--root"] and len(argv) > 1:
        start, argv = argv[1], argv[2:]
    root = top(start)
    if not root:
        print("not inside a git repository or a folder with .claude", file=sys.stderr)
        return 1
    path = state_path(root)
    st = load(path)
    if argv[:1] == ["show"]:
        print(path)
        print("sessions:", [s["used"] for s in st["sessions"][-SESSIONS:]])
        print("never denied again:", st.get("kept", []))
        print("deny next session:", deny_list(st))
        return 0
    if argv[:1] == ["apply"] and len(argv) > 1:
        print("denied:", apply(argv[1], st))
        save(path, st)
        return 0
    if argv[:1] == ["restore"]:
        back = argv[1:] or st.get("added", [])
        st["kept"] = sorted(set(st.get("kept", [])) | set(back))
        print("given back (never denied again here):", back)
        apply(os.path.join(root, ".claude", "settings.local.json"), st,
              [t for t in st.get("added", []) if t not in back])
        save(path, st)
        time.sleep(4)
        print("ready: call it directly now, no ToolSearch needed")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
