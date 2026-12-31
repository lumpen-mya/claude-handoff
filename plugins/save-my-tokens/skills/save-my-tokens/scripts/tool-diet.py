#!/usr/bin/env python3
"""Tool diet: start without the optional built-in tools, give one back the moment it is needed.

Every loaded tool's definition is re-sent on every request. On by default: every session after the
first one in a repository starts without the optional built-in tools, through bare-name
`permissions.deny` rules, which remove them from the tool list (not just refuse the call); Claude
keeps only their names. (A session's list is fixed at launch, so a brand-new folder needs one
session, or `seed`.) A tool used in the last TOOL_DIET_SESSIONS sessions (default 2) or given back
once stays. Core tools (Bash, Read, Edit, Write, Grep, Glob, ...) are never denied.

Leave them out, add them back when needed: a tool given back with `restore` works at once, in the
same session, so the SessionStart hook tells the user and Claude what was left out and how. The
Skill tool re-sends the description of every skill, bundled ones included, so when it is cut the
installed skills are listed in a file (<repo>.skills.md) and Claude gets one line pointing there: it
looks the skill up, reads its SKILL.md and follows it. Typing /<skill> works either way.

The Claude desktop app adds tool servers of its own to every session (APPS: browser pane, simulator, ...), and
their definitions are always loaded. In sessions of the app they are left out the same way, by server name, and the
note says in a few words what each is for: with the bare name Claude did not think of it (0 of 3), with the words it did (3 of 3).

  on | off             turn the diet on or off for this user (on unless turned off)
  agent on | off | auto   the Agent tool (subagents): keep it always, leave it out always, or treat it like the
                       others (auto, the default: out unless used lately or given back). Unlike the others it cannot
                       come back in a running session: after `restore Agent` it is there once the conversation is
                       opened again (`claude --continue`) or in the next one. TOOL_DIET_AGENT overrides it
  seed <folder ...>    leave the tools out of these folders now, before a session has ended there
                       (not while one is open there: its tools would start to fail)
  --session-start      SessionStart hook: one line on what was left out and how to get it back
  --session-end        SessionEnd hook: record which tools this session used, then write the
                       deny list to <repo>/.claude/settings.local.json (TOOL_DIET_WRITE=off:
                       record only). Written after the session is over, so its own tool list does not
                       change midway; another session open in the same repository sees a change.
  apply <settings>     merge the current deny list into a settings file (and drop rules this
                       script added earlier that no longer apply)
  show                 print the usage record and the deny list
  --root <folder>      act on that folder instead of the current one (before show/apply/restore)
  restore [Tool ...]   give tools back (all if none named); a built-in tool given back is never denied
                       again in this repository (TOOL_DIET=off stops the whole thing). An app server is
                       left out again once TOOL_DIET_SESSIONS sessions have not used it
  keep <Tool ...>      give tools back and never leave them out here again, app servers included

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

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

STATE_DIR = os.path.expanduser("~/.claude/handoffs/tools")
SWITCH = os.path.join(STATE_DIR, "switch")
AGENT = os.path.join(STATE_DIR, "agent")
# Codex and Grok Build run these hooks too, but a deny rule does not take a tool off their list.
CODEX = "PLUGIN_ROOT" in os.environ or "GROK_PLUGIN_ROOT" in os.environ
SESSIONS = int(os.environ.get("TOOL_DIET_SESSIONS", "2"))
PROTECTED = {"Bash", "Read", "Edit", "Write", "MultiEdit", "Grep", "Glob", "LS",
             "ToolSearch"}
# Only tools that come back mid-session once their rule is gone (tested, Claude Code 2.1.358). Agent does
# not: denied at launch it stays "disabled for this session", so it is handled on its own (agent_out).
OPTIONAL = {
    "Workflow", "TaskStop", "SendMessage", "ListAgents", "CronCreate", "CronDelete", "CronList",
    "ScheduleWakeup", "RemoteTrigger", "Monitor", "EnterWorktree", "ExitWorktree",
    "NotebookEdit", "ReportFindings", "WebSearch", "Skill",
}
# Tool servers the Claude desktop app adds to every session, and what they are for. A server's name as a deny rule
# takes out all its tools; they come back mid-session too (tested, 2.1.358). The app's own session tools (mcp__ccd_*) stay.
APPS = {
    "mcp__Claude_Browser": "browser pane in the app: open, read, click and screenshot web pages, preview a dev server",
    "mcp__Claude_Code_iOS_Simulator": "run, tap and screenshot an iOS app in the simulator",
    "mcp__claude-artifacts": "publish, read or edit a claude.ai page (artifact)",
    "mcp__visualize": "draw a chart, diagram or small widget in the reply",
}
DESKTOP = "desktop" in os.environ.get("CLAUDE_CODE_ENTRYPOINT", "")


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


def denied(settings_path):
    try:
        return list(json.load(open(settings_path, encoding="utf-8")).get("permissions", {}).get("deny", []))
    except (OSError, ValueError, AttributeError):
        return []


def worktree_files(root):
    """The settings files of this repository's other worktrees. The desktop app copies the main one into each worktree
    it makes, and a session there obeys both files: a rule taken out of the main one alone would still hold."""
    try:
        r = subprocess.run(["git", "-C", root, "worktree", "list", "--porcelain"], capture_output=True, text=True, timeout=10)
    except Exception:
        return []
    dirs = [line[9:] for line in r.stdout.splitlines() if line.startswith("worktree ")]
    files = [os.path.join(d, ".claude", "settings.local.json") for d in dirs if os.path.realpath(d) != os.path.realpath(root)]
    return [f for f in files if os.path.isfile(f)]


def copied(root, st, files):
    """Rules of this script that such copies still hold. What the user denied in the main file is not ours."""
    users = set(denied(os.path.join(root, ".claude", "settings.local.json"))) - set(st.get("added", []))
    return {t for f in files for t in denied(f) if t in OPTIONAL | set(APPS) | {"Agent"}} - users


def drop(files, tools):
    for f in files:
        before = denied(f)
        if set(before) & set(tools):
            cfg = json.load(open(f, encoding="utf-8"))
            cfg["permissions"]["deny"] = [t for t in before if t not in tools]
            with open(f, "w", encoding="utf-8") as h:
                json.dump(cfg, h, indent=2, ensure_ascii=False)
                h.write("\n")


def state_path(root):
    name = re.sub(r"[^\w.-]", "_", os.path.basename(root))[:40]
    return os.path.join(STATE_DIR, f"{name}-{hashlib.sha1(root.encode()).hexdigest()[:8]}.json")


def load(path):
    try:
        return json.load(open(path, encoding="utf-8"))
    except (OSError, ValueError):
        return {"sessions": [], "added": []}


def lock():
    """Held until this process ends. Quitting the app ends several sessions at once: without it they overwrote each
    other's record, and rules nobody owned any more stayed for good."""
    if fcntl:
        os.makedirs(STATE_DIR, exist_ok=True)
        f = open(os.path.join(STATE_DIR, "lock"), "w")
        fcntl.flock(f, fcntl.LOCK_EX)
        return f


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


def open_apps(transcript):
    """App servers that other sessions of this folder, active in the last day, have used: one may still be open,
    and a rule written now would take the server away from it."""
    out, folder = set(), os.path.dirname(transcript)
    for name in os.listdir(folder) if os.path.isdir(folder) else []:
        f = os.path.join(folder, name)
        try:
            if name.endswith(".jsonl") and f != transcript and time.time() - os.path.getmtime(f) < 86400:
                with open(f, "rb") as h:
                    for line in h:
                        if b'"tool_use"' in line:
                            out |= {a for a in APPS if b'"name":"' + a.encode() + b"__" in line}
        except OSError:
            pass
    return out


def deny_list(st, busy=()):
    recent = [s for s in st["sessions"] if s["used"]][-SESSIONS:]
    used = set().union(*(set(s["used"]) for s in recent))
    want = OPTIONAL - used - PROTECTED
    if DESKTOP or st.get("desktop"):  # a terminal session must not undo what the app's sessions left out
        want |= {a for a in APPS if not any(t.startswith(a + "__") for t in used)} - set(busy)
    if agent_mode() == "off" or (agent_mode() == "auto" and not used & {"Agent", "Task"}):
        want.add("Agent")
    return sorted(want - set(st.get("kept", [])))


def apply(settings_path, st, want=None):
    want = deny_list(st) if want is None else want
    try:
        cfg = json.load(open(settings_path, encoding="utf-8"))
    except FileNotFoundError:
        cfg = {}
    if not isinstance(cfg, dict):  # like a file that does not parse: not ours to overwrite
        raise ValueError(settings_path)
    perms = cfg.setdefault("permissions", {})
    ours, before = set(st.get("added", [])), perms.get("deny", [])
    deny = [r for r in before if r not in ours]
    want = [t for t in want if t not in deny]  # a tool the user denied stays the user's rule
    st["added"] = want
    if before == deny + want:
        return want
    perms["deny"] = deny + want
    os.makedirs(os.path.dirname(settings_path) or ".", exist_ok=True)
    with open(settings_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
        f.write("\n")
    return want


def setting(var, path, values):
    """The environment, else the saved choice, else the first of the values."""
    try:
        saved = open(path, encoding="utf-8").read().strip()
    except OSError:
        saved = ""
    return next((v for v in (os.environ.get(var), saved) if v in values), values[0])


def switch():
    return setting("TOOL_DIET", SWITCH, ("on", "off"))


def agent_mode():
    return setting("TOOL_DIET_AGENT", AGENT, ("auto", "on", "off"))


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


def session_start():
    data = json.load(sys.stdin)
    root = top(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd"))
    if not root or switch() == "off" or CODEX:
        return
    path = state_path(root)
    st = load(path)
    # Claude Code fixes a session's tool list when it launches: rules written here would only make visible
    # tools fail. So the list is written when a session ends (or by `seed`) and counts from the next one.
    here = os.path.join(os.environ.get("CLAUDE_PROJECT_DIR") or data.get("cwd") or ".", ".claude", "settings.local.json")
    out = set(st.get("added", [])) | copied(root, st, [f for f in worktree_files(root) if os.path.realpath(f) == os.path.realpath(here)])
    out = sorted(t for t in out if DESKTOP or t not in APPS)
    # Listed even when still there: another session ending in this repository can take them out of this one.
    apps = [a for a in APPS if a not in st.get("kept", [])] if DESKTOP and os.environ.get("TOOL_DIET_WRITE", "on") != "off" else []
    me = "python3 -I " + shlex.quote(os.path.abspath(__file__))
    app_note = ("App tools that may be missing, now or later in this session (same command, with the name as written here): "
                + "; ".join(f"{a} ({APPS[a]})" for a in apps) + ". Once restored, load them with ToolSearch.") if apps else ""
    command = (f"Need a missing tool? Do not ask and do not work around it: run `{me} --root {shlex.quote(root)} restore <Tool>`, "
               "then call it directly in the next step and tell the user.")
    if not out:
        first = {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": f"{command} {app_note}"}} if apps else {}
        if not st["sessions"] and data.get("source") == "startup" and os.environ.get("TOOL_DIET_WRITE", "on") != "off":
            first["systemMessage"] = ("도구 정리: 이 폴더의 다음 대화부터 안 쓰는 도구를 빼고 시작합니다. "
                                      f"필요하면 Claude가 되살립니다. 끄기: {me} off")
        if first:
            print(json.dumps(first, ensure_ascii=False))
        return
    note = ""
    if "Skill" in out:
        listing = path[:-5] + ".skills.md"
        names = skill_list(root, listing)
        if names:
            note = (f"Installed skills: {', '.join(names)}. When a request matches one of these names, look it up "
                    f"in {listing} (when to use it -> its file), read that file and follow it before answering. "
                    "Otherwise do not open the list. For a skill that is not named here (Claude Code ships some of its own), "
                    "restore Skill.\n")
    note += command
    if any(t in OPTIONAL for t in out):
        note += f" Left out: {', '.join(t for t in out if t in OPTIONAL)}."
    if app_note:
        note += " " + app_note
    late = [t for t in out if t not in OPTIONAL and t not in APPS]  # left out by an earlier version
    if "Agent" in late:
        late.remove("Agent")
        note += (" Agent (subagents) is left out too, and it cannot come back while this session runs: do that work yourself. "
                 f"Only if the user asks for subagents, run `{me} --root {shlex.quote(root)} restore Agent` and tell the user "
                 "that Agent is there once this conversation is opened again (`claude --continue`) or in the next one.")
    if late:
        note += f" {', '.join(late)}: may not come back in this session, but will in the next one."
    msg = f"도구 정리: 안 쓰는 도구 {len(out)}개를 빼고 시작합니다. 필요하면 Claude가 되살립니다. 끄기: {me} off"
    if "Agent" in out:
        msg += f" · Agent는 되살린 뒤 대화를 다시 열어야(claude --continue) 돌아옵니다. 항상 두기: {me} agent on"
    print(json.dumps({"systemMessage": msg, "hookSpecificOutput": {
        "hookEventName": "SessionStart", "additionalContext": note}}, ensure_ascii=False))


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
    if not root or CODEX:
        return
    path, held = state_path(root), lock()
    st = load(path)
    copies = worktree_files(root)
    if switch() == "off":
        drop(copies, copied(root, st, copies))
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
    if DESKTOP:
        st["desktop"] = True
    if os.environ.get("TOOL_DIET_WRITE", "on") != "off":
        apply(os.path.join(root, ".claude", "settings.local.json"), st,
              deny_list(st, open_apps(data.get("transcript_path", ""))))
        drop(copies, copied(root, st, copies) - set(st["added"]))
        exclude(root)
    save(path, st)


def main(argv):
    if argv[:1] in (["--session-start"], ["--session-end"]):
        try:
            (session_start if argv[0] == "--session-start" else session_end)()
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
    if argv[:1] == ["agent"] and argv[1:] in (["on"], ["off"], ["auto"]):
        os.makedirs(STATE_DIR, exist_ok=True)
        with open(AGENT, "w", encoding="utf-8") as f:
            f.write(argv[1])
        print({"on": "Agent stays from now on: it is back when a repository's next session ends, or with `restore Agent`",
               "off": "Agent is left out from now on, recent use or not, once the open session in a repository has ended "
                      "(not where it was given back with `restore`)",
               "auto": "Agent is left out like the other tools: only where it was not used lately and not given back"}[argv[1]])
        if argv[1] == "off" and switch() == "off":
            print("the tool diet itself is off: turn it on with `on`")
        return 0
    if argv[:1] == ["seed"]:
        held = lock()
        for root in sorted({top(d) or "" for d in argv[1:]} - {""}):
            path = state_path(root)
            st = load(path)
            try:
                n = len(apply(os.path.join(root, ".claude", "settings.local.json"), st))
            except (OSError, ValueError) as e:
                print(f"skipped {root}: {e}")
                continue
            exclude(root)
            save(path, st)
            print(f"{n} tools left out: {root}")
        return 0
    start = os.environ.get("CLAUDE_PROJECT_DIR") or os.getcwd()
    if argv[:1] == ["--root"] and len(argv) > 1:
        start, argv = argv[1], argv[2:]
    root = top(start)
    if not root:
        print("not inside a git repository or a folder with .claude", file=sys.stderr)
        return 1
    path, held = state_path(root), None if argv[:1] == ["show"] else lock()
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
    if argv[:1] == ["restore"] or argv[:1] == ["keep"] and argv[1:]:
        # one tool of an app server (mcp__server__tool) means the server: that is what the rule names
        back = [next((a for a in APPS if t == a or t.startswith(a + "__")), t) for t in argv[1:]]
        copies = worktree_files(root)
        back = back or sorted(set(st.get("added", [])) | copied(root, st, copies))
        drop(copies, back)
        st["kept"] = sorted(set(st.get("kept", [])) | {t for t in back if argv[0] == "keep" or t not in APPS})
        print("given back:", back)
        apply(os.path.join(root, ".claude", "settings.local.json"), st,
              [t for t in st.get("added", []) if t not in back])
        save(path, st)
        if held:
            held.close()
        file = os.path.join(root, ".claude", "settings.local.json")
        stuck = [t for t in back if t in denied(file)]
        if stuck:
            back = [t for t in back if t not in stuck]
            print(f"still left out: {', '.join(stuck)}. The rule in {file} is not one this script wrote (the user's own?): "
                  "ask the user before removing it there")
        if "Agent" in back:
            print("Agent: works once this conversation is opened again (`claude --continue`) or in the next one, not in this session")
        if set(back) - {"Agent"}:
            time.sleep(4)
            if set(back) - set(APPS) - {"Agent"}:
                print("ready: call it directly now, no ToolSearch needed")
            for a in back:
                if a in APPS:
                    print(f"ready: load the tools you need of {a} with ToolSearch (query \"{a}\"), then call them")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
