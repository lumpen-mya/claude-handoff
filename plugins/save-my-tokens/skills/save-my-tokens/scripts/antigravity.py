#!/usr/bin/env python3
"""The one hook for Google Antigravity (hooks.json in the plugin's root folder). Antigravity's payloads and answers
have their own format, so this translates both and leaves the work to the scripts the other tools use.

  SessionStart               repo facts
  PreInvocation              idle and context notice, before the first model call of a turn only
  PostToolUse, run_command   fold the output, repeated-failure notice, learn repo facts
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
HEAD = re.compile(r"Command exited with code (-?\d+)\.")
CUT = "The tool's output was truncated"


def load(name):
    import importlib.util  # not on top: this file starts before every model call and mostly has nothing to do
    spec = importlib.util.spec_from_file_location(re.sub(r"\W", "_", name), os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def ask(name, func, payload):
    """Run a check of the other scripts in this process -> what it tells the model, or ''."""
    import contextlib
    import io
    out, sys.stdin = io.StringIO(), io.StringIO(json.dumps(payload))
    try:
        with contextlib.redirect_stdout(out):
            getattr(load(name), func)()
        return json.loads(out.getvalue())["hookSpecificOutput"]["additionalContext"]
    except Exception:
        return ""


def step(text, shown=""):
    return {"systemMessage": {"systemMessage": text, **({"metadata": {"user_markdown": shown}} if shown else {})}}


def fit(compact, lines, log, text):
    """The usual fold is longer than Antigravity's own cut (`text`) when the lines are long. If that cut lost error
    lines: what fits of the usual fold, the first errors before the rest of the end and the start. Else None."""
    n, there = len(lines), set(compact.clean(text))
    errors = [i for i in range(5, n - 5) if compact.IMPORTANT.search(lines[i])]
    if all(lines[i] in there for i in errors):
        return None
    keep = {*range(5), *range(max(n - 5, 0), n)}
    room = len(text) - sum(len(lines[i]) + 1 for i in keep) - len(log) - 200  # 200: the two notes
    for i in [*errors, *range(n - 6, max(4, n - 1 - compact.TAIL), -1), *range(5, min(compact.HEAD, n - 5))]:
        if i not in keep:
            room -= len(lines[i]) + 1
            if room < 0:
                break
            keep.add(i)
    gone = [i for i in range(n) if i not in keep]
    if not gone:
        return "\n".join(lines + [f"… long lines shortened, redraws and repeated lines removed — full output: {log} …"]) + "\n"
    first, last = gone[0], gone[-1] + 1
    errors = [i for i in errors if first <= i < last]
    shown = [lines[i] for i in errors if i in keep]
    left = len(errors) - len(shown)
    return "\n".join([*lines[:first], f"… {last - first} lines folded; {len(shown)} of {len(errors)} error/warning-looking lines kept — full output: {log} …",
                      *shown, f"… {left} more error/warning-looking lines are only in that file …" if left else "…", *lines[last:]]) + "\n"


def fold(data, cmd, text):
    """The result as the model would get it -> folded, or None. Over 10,240 characters Antigravity cuts it itself,
    errors in the middle included, and names the file of the whole output."""
    compact = load("compact")
    if os.environ.get("HANDOFF_COMPACT", "on") == "off" or compact.untouched(cmd):
        return None
    path = os.path.join(os.path.dirname(os.path.dirname(data.get("transcriptPath") or "")), "steps", str(data.get("stepIdx")), "output.txt")
    cut = text.startswith(CUT)
    if cut and not os.path.isfile(path):
        named = re.search(r"file://(/\S+)/output\.txt", text)
        from urllib.parse import unquote
        path = unquote(named.group(1)) + "/output.txt" if named else ""
        if not os.path.isfile(path):
            return None  # only the cut text is left, and it is the best there is
    if os.getpid() % 50 == 0:
        compact.prune()
    return compact.grok_fold(text, path, cut, lambda lines, log: fit(compact, lines, log, text))


def post(data):
    call, text = data.get("toolCall") or {}, data.get("result")
    cmd = (call.get("args") or {}).get("CommandLine")
    if call.get("name") != "run_command" or not isinstance(cmd, str) or not isinstance(text, str) or not text:
        return {}
    try:
        new = fold(data, cmd, text)
    except Exception:
        new = None
    seen = [l for l in (new or text).splitlines() if not l.startswith(("… ", CUT))]
    code = next((int(m.group(1)) for m in map(HEAD.fullmatch, seen[:6]) if m), 0)
    body = "\n".join(l for l in seen if not HEAD.fullmatch(l))
    payload = {"session_id": data.get("conversationId"), "cwd": data.get("cwd"), "tool_name": "Bash", "tool_input": {"command": cmd},
               "hook_event_name": "PostToolUse", "tool_response": {"stdout": body, "stderr": f"exit code {abs(code)}" if code else ""}}
    notes = [ask("loop-guard", "main", payload), ask("repo-facts", "tool_hook", {**payload, **({"error": "failed"} if code else {})})]
    notes = "".join(f"\n\n[save-my-tokens] {n}" for n in notes if n)
    return {"overwriteResult": (new or text) + notes} if new or notes else {}


def guard(name, data, sid):
    import subprocess
    out = subprocess.run(["bash", os.path.join(HERE, name)], capture_output=True, text=True, timeout=8, env={**os.environ, "PLUGIN_ROOT": HERE},
                         input=json.dumps({"session_id": sid, "transcript_path": data.get("transcriptPath")})).stdout
    return json.loads(out) if out.strip() else {}


def pre(data):
    if data.get("invocationNum"):  # protojson may leave a 0 out
        return {}
    sid = data["conversationId"]
    held = guard("idle-cache-guard.sh", data, sid)
    if held:
        return {"injectSteps": [{"errorMessage": {"userMessage": held["reason"]}}], "terminationBehavior": "terminate"}
    with open(data["transcriptPath"], "rb") as f:  # each compaction starts the notices over
        sid += "-" + str(f.read().count(b'"type":"CHECKPOINT"'))
    told = guard("context-size-guard.sh", data, sid)
    return {"injectSteps": [step(told["hookSpecificOutput"]["additionalContext"], told["systemMessage"])]} if told else {}


def main():
    data = json.load(sys.stdin)
    os.environ.pop("GROK_PLUGIN_ROOT", None)
    event = data.get("hookEventName")
    if event == "PostToolUse":
        return post(data)
    if data.get("rootConversationId", data.get("conversationId")) != data.get("conversationId"):
        return {}  # a subagent: nobody reads its notices
    if event == "PreInvocation":
        return pre(data)
    facts = ask("repo-facts", "session_start", {"cwd": data.get("cwd")}) if event == "SessionStart" else ""
    return {"injectSteps": [step(facts)]} if facts else {}


if __name__ == "__main__":
    try:
        answer = main()
    except Exception:
        answer = {}
    print(json.dumps(answer))
