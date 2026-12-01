#!/usr/bin/env python3
"""Shrink a captured Bash output before Claude reads it (RTK-style, no extra binary).

Usage: PostToolUse(Bash) hook `python3 compact.py --post` (registered by the plugin),
or by hand `python3 compact.py <log-file>` to fold a saved log.

Short output (<= LINES lines and <= CHARS chars after cleaning) is printed unchanged.
Long output keeps the head, the tail and every error-looking line from the middle,
and points to the full log so nothing is lost. Each run adds one line to stats.tsv
(original chars, shown chars) — `compact.py --stats` prints the saving, like `rtk gain`.
"""
import os
import re
import sys
import time

LINES = int(os.environ.get("HANDOFF_COMPACT_LINES", "80"))
CHARS = int(os.environ.get("HANDOFF_COMPACT_CHARS", "8000"))
HEAD, TAIL, KEEP = 25, 40, 40
LINE_MAX = 400
LOG_DIR = os.path.expanduser("~/.claude/handoffs/logs")
STATS = os.path.join(LOG_DIR, "stats.tsv")
ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]|\x1b\][^\x07]*\x07")
IMPORTANT = re.compile(
    r"error|fail|panic|exception|traceback|warn|assert|denied|not found|cannot|unable|"
    r"✗|✖|×|FAIL|ERR!|\bE\s|^\s*at\s|:\d+:\d+",
    re.I,
)


def clean(text):
    out, prev, rep = [], None, 0
    for raw in text.split("\n"):
        line = ANSI.sub("", raw).rstrip()
        if "\r" in line:  # progress bars: keep only the last redraw
            line = line.split("\r")[-1]
        if len(line) > LINE_MAX:
            line = line[:LINE_MAX] + f" … (+{len(line) - LINE_MAX} chars)"
        if line == prev:
            rep += 1
            continue
        if rep:
            out.append(f"  … same line ×{rep} more")
            rep = 0
        out.append(line)
        prev = line
    if rep:
        out.append(f"  … same line ×{rep} more")
    while out and not out[-1]:
        out.pop()
    return out


def shrink(lines, log):
    if len(lines) <= LINES and sum(len(l) + 1 for l in lines) <= CHARS:
        return lines
    head, tail, mid = lines[:HEAD], lines[-TAIL:], lines[HEAD:-TAIL]
    keep = [l for l in mid if IMPORTANT.search(l)]
    shown = keep[:KEEP]
    note = [f"… {len(mid)} lines folded"]
    if shown:
        note[0] += f"; {len(keep)} error/warning-looking lines kept" + (
            f" (first {KEEP})" if len(keep) > KEEP else "")
    note[0] += f" — full output: {log} …"
    return head + note + shown + (["…"] if shown else []) + tail


def stats():
    rows = []
    try:
        with open(STATS) as f:
            rows = [l.split("\t") for l in f if l.strip()]
    except OSError:
        pass
    n = len(rows)
    orig = sum(int(r[1]) for r in rows)
    shown = sum(int(r[2]) for r in rows)
    folded = sum(1 for r in rows if int(r[2]) < int(r[1]))
    pct = 100 * (orig - shown) / orig if orig else 0
    print(f"runs {n} · shortened {folded} · chars {orig:,} → {shown:,} "
          f"(saved {orig - shown:,}, {pct:.0f}% · ≈{(orig - shown) // 4:,} tokens)")


def prune():
    cut = time.time() - 3 * 86400
    try:
        for name in os.listdir(LOG_DIR):
            p = os.path.join(LOG_DIR, name)
            if name.endswith(".log") and os.path.getmtime(p) < cut:
                os.remove(p)
    except OSError:
        pass


def record(orig, shown):
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(STATS, "a") as f:
            f.write(f"{int(time.time())}\t{orig}\t{shown}\n")
    except OSError:
        pass


EXACT = {"cat", "head", "tail", "sed", "awk", "less", "more", "echo", "printf", "jq",
         "base64", "xxd", "od", "pbpaste", "claude"}
BOUNDED = re.compile(r"\|\s*(head|tail|wc|less|more)\b|(^|[^0-9&])>\s*[^&\s]")


def post():
    """PostToolUse(Bash): fold a finished command's stdout/stderr via updatedToolOutput.
    Works in every permission mode because the command itself is never changed
    (measured 2026-12-01 in default, acceptEdits, plan and bypassPermissions, including a
    command that exited 1)."""
    import json
    if os.environ.get("HANDOFF_COMPACT", "on") == "off":
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    cmd = (data.get("tool_input") or {}).get("command") or ""
    res = data.get("tool_response")
    if not isinstance(res, dict) or res.get("isImage") or res.get("backgroundTaskId"):
        return
    if "__hc_log" in cmd or "HANDOFF_RAW=1" in cmd or BOUNDED.search(cmd):
        return
    first = re.sub(r"^\s*(cd [^;&]*(;|&&)\s*)*", "", cmd)
    first = re.sub(r"^([A-Za-z_]\w*=\S*\s+)*", "", first).split(" ", 1)[0]
    if first in EXACT:
        return
    out, err = res.get("stdout") or "", res.get("stderr") or ""
    if not isinstance(out, str) or not isinstance(err, str):
        return
    log = os.path.join(LOG_DIR, time.strftime("bash-%Y%m%d-%H%M%S-") + str(os.getpid()) + ".log")
    new = {}
    for key, text in (("stdout", out), ("stderr", err)):
        lines = clean(text)
        folded = shrink(lines, log)
        new[key] = "\n".join(folded) if folded is not lines else None
    if new["stdout"] is None and new["stderr"] is None:
        record(len(out) + len(err), len(out) + len(err))
        return
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(log, "w") as f:
            f.write(out + ("\n--- stderr ---\n" + err if err else ""))
    except OSError:
        return  # no log, no folding: never hide output we cannot give back
    so = new["stdout"] if new["stdout"] is not None else out
    se = new["stderr"] if new["stderr"] is not None else err
    record(len(out) + len(err), len(so) + len(se))
    upd = dict(res)
    upd["stdout"], upd["stderr"] = so, se
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "updatedToolOutput": upd}}, ensure_ascii=False))
    if os.getpid() % 50 == 0:
        prune()


def main():
    if sys.argv[1:2] == ["--stats"]:
        return stats()
    if sys.argv[1:2] == ["--post"]:
        return post()
    log = sys.argv[1]
    try:
        with open(log, "rb") as f:
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return
    lines = clean(text)
    out = shrink(lines, log)
    body = "\n".join(out)
    if body:
        print(body)
    if out is lines:  # nothing folded: the log is not needed
        try:
            os.remove(log)
        except OSError:
            pass
    try:
        with open(STATS, "a") as f:
            f.write(f"{int(time.time())}\t{len(text)}\t{len(body) if out is not lines else len(text)}\n")
    except OSError:
        pass
    if hash(log) % 50 == 0:
        prune()


if __name__ == "__main__":
    main()
