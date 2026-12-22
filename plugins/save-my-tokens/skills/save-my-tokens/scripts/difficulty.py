#!/usr/bin/env python3
import json
import os
import re
import sys

STATE_DIR = os.path.expanduser("~/.claude/handoffs/state")
LIM = {k: int(os.environ.get(f"DIFFICULTY_{k.upper()}", v))
       for k, v in (("calls", 20), ("fails", 3), ("files", 3), ("churn", 4))}
ERR = re.compile(r"error|exception|traceback|failed|failure|not found|denied|cannot|"
                 r"no such|invalid|refused|timed? ?out", re.I)
EXIT = re.compile(r"exit (code|status) [1-9]\d*", re.I)
EDIT_TOOLS = {"Edit", "MultiEdit", "Write", "NotebookEdit"}

NOTE = ("This task has turned hard ({why}). From here, keep economizing on reading and searching, "
        "but do NOT economize on verification: run the relevant tests to completion, read failing "
        "output in full (long Bash output is no longer folded as tightly; HANDOFF_RAW=1 shows all), "
        "and before finishing re-check the fix against the original request and its edge cases.")


def sid_of(data):
    return re.sub(r"[^\w-]", "_", str(data.get("session_id") or "x"))[:80]


def flag_path(sid):
    return os.path.join(STATE_DIR, f"hard-{sid}")


def is_hard(session_id):
    return os.path.exists(flag_path(re.sub(r"[^\w-]", "_", str(session_id or "x"))[:80]))


def first_error(event, res):
    if not isinstance(res, dict):
        res = {"stderr": str(res or "")}
    out, err = str(res.get("stdout") or ""), str(res.get("stderr") or "")
    text = err + "\n" + out
    if not (event == "PostToolUseFailure" or EXIT.search(text)):
        return None
    line = next((l.strip() for l in text.splitlines() if ERR.search(l)), "") or "failed"
    return re.sub(r"\d+", "N", line)[:160]


def main():
    if os.environ.get("DIFFICULTY", "off") != "on":
        return
    data = json.load(sys.stdin)
    sid = sid_of(data)
    if os.path.exists(flag_path(sid)):
        return
    path = os.path.join(STATE_DIR, f"difficulty-{sid}.json")
    try:
        st = json.load(open(path))
    except (OSError, ValueError):
        st = {"calls": 0, "fails": [], "edits": {}}
    st["calls"] += 1
    tool = data.get("tool_name") or ""
    event = data.get("hook_event_name") or ""
    if tool == "Bash":
        e = first_error(event, data.get("tool_response", data.get("error")))
        if e and e not in st["fails"]:
            st["fails"].append(e)
    if tool in EDIT_TOOLS:
        f = (data.get("tool_input") or {}).get("file_path") or ""
        if f:
            st["edits"][f] = st["edits"].get(f, 0) + 1
    why = []
    if st["calls"] >= LIM["calls"]:
        why.append(f"{st['calls']} tool calls")
    if len(st["fails"]) >= LIM["fails"]:
        why.append(f"{len(st['fails'])} different failures")
    if len(st["edits"]) >= LIM["files"]:
        why.append(f"{len(st['edits'])} files edited")
    if st["edits"] and max(st["edits"].values()) >= LIM["churn"]:
        why.append(f"{max(st['edits'].values())} edits to one file")
    os.makedirs(STATE_DIR, exist_ok=True)
    if why:
        open(flag_path(sid), "w").write(", ".join(why))
        try:
            os.remove(path)
        except OSError:
            pass
        print(json.dumps({"systemMessage": "어려운 작업으로 판단 — 검증은 아끼지 않도록 전환했습니다.",
                          "hookSpecificOutput": {"hookEventName": event or "PostToolUse",
                                                 "additionalContext": NOTE.format(why=", ".join(why))}}))
        return
    with open(path, "w") as fh:
        json.dump(st, fh)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
