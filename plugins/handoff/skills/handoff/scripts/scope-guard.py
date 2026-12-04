#!/usr/bin/env python3
"""PreToolUse hook: per-subagent read/write scope limits plus a cap on denials.

Policy file: ~/.claude/handoffs/scope/<agent_type>.json (no file = no limits; the main session always passes).
{
  "root": "/abs/project",                       # base for relative paths (default: cwd from the hook input)
  "read":  [{"path": "src/a.ts", "from": 10, "to": 80}, {"path": "src/lib/**"}],  # if present, an allowlist
  "deny_read": ["src/**"],                      # read-deny globs
  "write": ["board/section-A.md"],              # if present, only these globs are writable
  "bash": "deny",                               # deny Bash entirely (blocks read bypass)
  "max_denials": 2                              # after this many denials switch to a "report it" instruction (default 2)
}
Denials are counted in ~/.claude/handoffs/scope/.state/<agent_id>.n.
"""
import fnmatch, json, os, re, sys

BASE = os.environ.get("SCOPE_GUARD_DIR") or os.path.expanduser("~/.claude/handoffs/scope")
READ_TOOLS = {"Read"}
SEARCH_TOOLS = {"Grep", "Glob"}
WRITE_TOOLS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def out(reason, n, mx):
    if n > mx:
        reason += f" [denial #{n}: stop retrying, write this reason under Blocked in your result note and report]"
    else:
        reason += f" [denial {n}/{mx}]"
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
          "permissionDecision": "deny", "permissionDecisionReason": reason}}, ensure_ascii=False))


def match(path, pat, root):
    pat = pat if os.path.isabs(pat) else os.path.join(root, pat)
    pat = os.path.normpath(pat)
    if pat.endswith("/**"):
        return path == pat[:-3] or path.startswith(pat[:-3] + "/")
    return fnmatch.fnmatch(path, pat)


def main():
    try:
        d = json.load(sys.stdin)
    except ValueError:
        return
    at = d.get("agent_type")
    if not at:  # main session
        return
    pf = os.path.join(BASE, re.sub(r"[^\w.-]", "_", at) + ".json")
    try:
        pol = json.load(open(pf))
    except (OSError, ValueError):
        return
    tool, ti = d.get("tool_name", ""), d.get("tool_input") or {}
    root = os.path.realpath(pol.get("root") or d.get("cwd") or ".")
    mx = int(pol.get("max_denials", 2))
    reason = None

    def absp(p):
        return os.path.realpath(p if os.path.isabs(p) else os.path.join(root, p))

    if tool == "Bash" and pol.get("bash") == "deny":
        reason = "This agent may not use Bash (it would bypass the read scope)."
    elif tool in READ_TOOLS | SEARCH_TOOLS:
        p = ti.get("file_path") or ti.get("path") or root
        p = absp(p)
        for pat in pol.get("deny_read", []):
            if match(p, pat, root):
                reason = f"Read denied for this path: {os.path.relpath(p, root)}"
                break
        allow = pol.get("read")
        if reason is None and allow is not None:
            hit = [a for a in allow if match(p, a["path"], root)]
            if tool in SEARCH_TOOLS:
                ok = bool(hit)
            elif not hit:
                ok = False
            else:
                a = hit[0]
                if "from" not in a and "to" not in a:
                    ok = True
                else:
                    s = int(ti.get("offset") or 1)
                    e = s + int(ti["limit"]) - 1 if ti.get("limit") else None
                    ok = e is not None and s >= int(a.get("from", 1)) and e <= int(a.get("to", 10**9))
            if not ok:
                lst = ", ".join(a["path"] + (f":{a.get('from',1)}-{a.get('to','end')}" if "from" in a or "to" in a else "") for a in allow)
                reason = f"Outside the read range assigned by the lead. Allowed: {lst} (pass Read offset/limit inside the range)"
    elif tool in WRITE_TOOLS:
        p = ti.get("file_path") or ti.get("notebook_path")
        allow = pol.get("write")
        if p and allow is not None and not any(match(absp(p), a, root) for a in allow):
            reason = f"Outside your assigned write scope. Allowed: {', '.join(allow)}"
    if reason is None:
        return
    sd = os.path.join(BASE, ".state")
    os.makedirs(sd, exist_ok=True)
    sf = os.path.join(sd, re.sub(r"[^\w.-]", "_", d.get("agent_id") or at) + ".n")
    try:
        n = int(open(sf).read() or 0) + 1
    except (OSError, ValueError):
        n = 1
    open(sf, "w").write(str(n))
    out(reason, n, mx)


if __name__ == "__main__":
    main()
