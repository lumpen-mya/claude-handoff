#!/usr/bin/env python3
"""SubagentStop hook: enforce the subagent final output format (json | diff), at most 2 retries.

Config: ~/.claude/handoffs/scope/format.json  e.g. {"handoff-runner": "json", "handoff-helper": "diff"}
(no file or no entry for the agent_type = pass). A wrong format is sent back with decision:block.
json = the whole final message is one JSON object (no code fence or prose), diff = unified diff only.
"""
import json, os, re, sys

BASE = os.environ.get("SCOPE_GUARD_DIR") or os.path.expanduser("~/.claude/handoffs/scope")
MAX_RETRY = 2


def check(kind, text):
    t = text.strip()
    if kind == "json":
        try:
            return isinstance(json.loads(t), dict)
        except ValueError:
            return False
    if kind == "diff":
        lines = t.splitlines()
        return bool(lines) and re.match(r"(diff --git |--- |Index: )", lines[0]) and any(l.startswith("@@") for l in lines) \
            and all(re.match(r"(diff |index |--- |\+\+\+ |@@|[ +\\-]|$|new file|deleted file|similarity|rename )", l) for l in lines)
    return True


def main():
    try:
        d = json.load(sys.stdin)
    except ValueError:
        return
    at = d.get("agent_type")
    if not at:
        return
    try:
        kind = json.load(open(os.path.join(BASE, "format.json"))).get(at)
    except (OSError, ValueError):
        return
    if not kind or check(kind, d.get("last_assistant_message") or ""):
        return
    sd = os.path.join(BASE, ".state")
    os.makedirs(sd, exist_ok=True)
    sf = os.path.join(sd, re.sub(r"[^\w.-]", "_", d.get("agent_id") or at) + ".fmt")
    try:
        n = int(open(sf).read() or 0) + 1
    except (OSError, ValueError):
        n = 1
    if n > MAX_RETRY:
        return  # over the cap: stop blocking and let it through (the caller sees the format error)
    open(sf, "w").write(str(n))
    ex = '{"status":"done|partial|failed","result":"<path>","done":[],"next":[],"blocked":[]}' if kind == "json" else "unified diff only"
    print(json.dumps({"decision": "block", "reason":
          f"Output format violation (only {kind} allowed, no prose or code fences). Output the same content again as {kind} only. Example: {ex} [retry {n}/{MAX_RETRY}]"},
          ensure_ascii=False))


if __name__ == "__main__":
    main()
