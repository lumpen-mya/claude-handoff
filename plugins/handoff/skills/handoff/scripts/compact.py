#!/usr/bin/env python3
"""Shrink a captured Bash output before Claude reads it (RTK-style, no extra binary).

Usage (written by compact-hook.sh, not by hand):
    python3 compact.py <log-file> <exit-code>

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


def main():
    if sys.argv[1:2] == ["--stats"]:
        return stats()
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
