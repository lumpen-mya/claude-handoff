#!/usr/bin/env python3
"""Compact large conversations earlier: sets Claude Code's own `autoCompactWindow` to 200,000 tokens, once.

Without it a model with a large context compacts at about 365K tokens, and until then every request reads all of that again.
Claude Code starts about 33K below the window, so 200,000 means about 167K: after the notice at 150K
(context-size-guard.sh), which leaves room to finish the task and compact at a better moment. A hook cannot start a
compaction itself, so this is a setting.

  --session-start   SessionStart hook: write it to the user's settings.json the first time, and never again. Not if the
                    user has chosen anything about compaction there or in the environment. AUTO_COMPACT=off: do nothing
  --pre-compact     PreCompact hook: tells Claude Code what the summary must keep, unless the user said it with /compact
  on | off          write it now, or take it out again (only the value this script wrote) and leave it out
  show              what is set
"""
import json
import os
import shlex
import sys
import tempfile

WINDOW = 200000
HOME = os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")
SETTINGS = os.path.realpath(os.path.join(HOME, "settings.json"))  # dotfiles are often links: write the file itself
STATE = os.path.expanduser("~/.claude/handoffs/tools/auto-compact")
ENV = ("CLAUDE_CODE_AUTO_COMPACT_WINDOW", "CLAUDE_AUTOCOMPACT_PCT_OVERRIDE", "DISABLE_AUTO_COMPACT", "DISABLE_COMPACT")

# The headings of the handoff note in SKILL.md, as an instruction for the summary.
KEEP = """Write the summary for someone who continues this work without having seen it. Keep, as short facts:
1. What the user asked for, close to their own words, and every instruction, preference or correction of theirs that still holds.
2. Decisions made and why, and questions that are still open.
3. Exact paths, symbols, commands, commit hashes and values that the remaining work needs.
4. What was changed, what was checked with which result, and what was not checked.
5. What is still running or awaited: background tasks, servers, ports, results.
6. Approaches that failed and must not be tried again.
7. What is left to do, in order, and the immediate next step.
Leave out how finished steps were done, command output, and file contents that can be read again: give the path instead."""


def load():
    if not os.path.exists(SETTINGS):
        return {}
    with open(SETTINGS, encoding="utf-8") as f:
        s = json.load(f)
    if not isinstance(s, dict):
        raise ValueError("settings.json is not an object")
    return s


def save(s):
    os.makedirs(os.path.dirname(SETTINGS), exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(SETTINGS), prefix=".settings-")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
        f.write("\n")
    if os.path.exists(SETTINGS):
        os.chmod(tmp, os.stat(SETTINGS).st_mode & 0o777)
    os.replace(tmp, SETTINGS)


def mark(text):
    os.makedirs(os.path.dirname(STATE), exist_ok=True)
    with open(STATE, "w") as f:
        f.write(text + "\n")


def chosen(s):
    """The user's own choice about compaction, wherever it is."""
    models = s.get("modelSettings")
    return ([k for k in ("autoCompactWindow", "autoCompactEnabled") if k in s] + [k for k in ENV if k in os.environ or k in (s.get("env") or {})]
            + [f"modelSettings.{m}" for m, v in (models.items() if isinstance(models, dict) else ()) if isinstance(v, dict) and "autoCompactWindow" in v])


def session_start():
    if os.environ.get("AUTO_COMPACT") == "off" or {"PLUGIN_ROOT", "GROK_PLUGIN_ROOT"} & set(os.environ) or os.path.exists(STATE):
        return
    s = load()
    if chosen(s):
        return
    save({**s, "autoCompactWindow": WINDOW})
    mark(str(WINDOW))
    print(json.dumps({"systemMessage": "자동 압축: 이제 대화가 약 16만 7천 토큰이 되면 압축합니다(Claude Code 설정 autoCompactWindow를 20만으로 바꿨습니다). "
                      f"끄기: python3 -I {shlex.quote(os.path.abspath(__file__))} off"}, ensure_ascii=False))


def pre_compact():
    if os.environ.get("AUTO_COMPACT") == "off" or {"PLUGIN_ROOT", "GROK_PLUGIN_ROOT"} & set(os.environ):
        return
    if not (json.load(sys.stdin).get("custom_instructions") or "").strip():
        print(KEEP)


def main(arg):
    if arg in ("--session-start", "--pre-compact"):
        try:
            (session_start if arg == "--session-start" else pre_compact)()
        except (OSError, ValueError):  # a settings file or input that cannot be read is left alone
            pass
        return 0
    if arg not in ("on", "off", "show"):
        print(__doc__)
        return 1
    s = load()
    if arg == "on":
        save({**s, "autoCompactWindow": WINDOW})
        mark(str(WINDOW))
    elif arg == "off":
        if os.path.exists(STATE) and s.get("autoCompactWindow") == WINDOW and open(STATE).read().strip() == str(WINDOW):
            save({k: v for k, v in s.items() if k != "autoCompactWindow"})
        mark("off")
    s = load()
    print("autoCompactWindow:", s.get("autoCompactWindow", "not set (Claude Code's default)"), "| also set:", ", ".join(k for k in chosen(s) if k != "autoCompactWindow") or "nothing")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else ""))
