#!/usr/bin/env python3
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
    # few lines share the whole budget (a one-line JSON keeps about CHARS); 30 is room for the "+n chars" mark
    most = max(LINE_MAX, CHARS // (text.strip().count("\n") + 1) - 30)
    for raw in text.split("\n"):
        line = ANSI.sub("", raw).rstrip()
        if "\r" in line:
            line = line.split("\r")[-1]
        if len(line) > most:
            line = line[:most] + f" … (+{len(line) - most} chars)"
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


def fitting(lines, most, room):
    """How many of `lines` fit in `room` characters, `most` at the most."""
    n = 0
    while n < min(most, len(lines)) and room > len(lines[n]):
        room -= len(lines[n]) + 1
        n += 1
    return n


def shrink(lines, log, size):
    """`lines` folded, or `lines` itself if they are short or folding would not be shorter than `size`, the length
    of the text they came from."""
    if len(lines) <= LINES and sum(len(l) + 1 for l in lines) <= CHARS:
        if size <= CHARS:
            return lines
        # the text was long, only cutting its lines (or dropping redraws and repeats) made it fit: show that, not the text
        out = lines + [f"… long or repeated lines cut — full output: {log} …"]
        return out if sum(len(l) + 1 for l in out) < size else lines
    first, last = HEAD, TAIL
    if len(lines) <= max(LINES, HEAD + TAIL):  # few but long lines: count characters, or start and end overlap
        first = fitting(lines, HEAD, CHARS * HEAD // (HEAD + TAIL))
        last = fitting(lines[first:][::-1], TAIL, CHARS * TAIL // (HEAD + TAIL))
    end = len(lines) - last
    head, tail, mid = lines[:first], lines[end:], lines[first:end]
    keep = [l for l in mid if IMPORTANT.search(l)]
    shown = keep[:KEEP]
    note = [f"… {len(mid)} lines folded"]
    if shown:
        note[0] += f"; {len(keep)} error/warning-looking lines kept" + (
            f" (first {KEEP})" if len(keep) > KEEP else "")
    note[0] += f" — full output: {log} …"
    out = head + note + shown + (["…"] if shown else []) + tail
    return out if sum(len(l) + 1 for l in out) < size else lines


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


def untouched(cmd):
    if "__hc_log" in cmd or "HANDOFF_RAW=1" in cmd or BOUNDED.search(cmd):
        return True
    first = re.sub(r"^\s*(cd [^;&]*(;|&&)\s*)*", "", cmd)
    first = re.sub(r"^([A-Za-z_]\w*=\S*\s+)*", "", first).split(" ", 1)[0]
    return first in EXACT


def post():
    import json
    if os.environ.get("HANDOFF_COMPACT", "on") == "off":
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    global LINES, CHARS, HEAD, TAIL, KEEP
    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        from difficulty import is_hard
        if is_hard(data.get("session_id")):
            LINES, CHARS, HEAD, TAIL, KEEP = LINES * 3, CHARS * 3, HEAD * 2, TAIL * 2, KEEP * 3
    except Exception:
        pass
    cmd = (data.get("tool_input") or {}).get("command") or ""
    res = data.get("tool_response")
    if "GROK_PLUGIN_ROOT" in os.environ:
        return post_grok(cmd, res)
    if not isinstance(res, dict) or res.get("isImage") or res.get("backgroundTaskId"):
        return
    if untouched(cmd):
        return
    out, err = res.get("stdout") or "", res.get("stderr") or ""
    if not isinstance(out, str) or not isinstance(err, str):
        return
    log = os.path.join(LOG_DIR, time.strftime("bash-%Y%m%d-%H%M%S-") + str(os.getpid()) + ".log")
    new = {}
    for key, text in (("stdout", out), ("stderr", err)):
        lines = clean(text)
        folded = shrink(lines, log, len(text))
        new[key] = "\n".join(folded) if folded is not lines else None
    if new["stdout"] is None and new["stderr"] is None:
        record(len(out) + len(err), len(out) + len(err))
        return
    try:
        os.makedirs(LOG_DIR, exist_ok=True)
        with open(log, "w") as f:
            f.write(out + ("\n--- stderr ---\n" + err if err else ""))
    except OSError:
        return
    so = new["stdout"] if new["stdout"] is not None else out
    se = new["stderr"] if new["stderr"] is not None else err
    record(len(out) + len(err), len(so) + len(se))
    upd = dict(res)
    upd["stdout"], upd["stderr"] = so, se
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                             "updatedToolOutput": upd}}, ensure_ascii=False))
    if os.getpid() % 50 == 0:
        prune()


# Grok Build cuts a result itself: the model reads the start and the end, 20,000 characters or more, errors in
# between are lost, and the whole output stays in a file of the session. So fold that file, and point to it.
GROK_HEAD = re.compile(r"(exit: .*?)(?: \[truncated: .* full output at: (.+)\])?")


def grok_fold(text, path, cut, fit=None):
    """`text` as Grok would show it -> the folded whole output, or None to leave it alone. If that would be longer
    than `text`, `fit` (Antigravity only) may have another try."""
    full, limit = text, 10_000_000
    try:
        with open(path, "rb") as f:
            raw = f.read(limit)
            if os.path.getsize(path) > 2 * limit:
                f.seek(-limit, 2)
                raw += "\n… error lines from here on were not searched …\n".encode()
            full = (raw + f.read()).decode("utf-8", "replace")
    except (OSError, TypeError, ValueError):
        path = None
    log = path or os.path.join(LOG_DIR, time.strftime("grok-%Y%m%d-%H%M%S-") + str(os.getpid()) + ".log")
    lines = clean(full)
    out = shrink(lines, log, len(full))
    if out is lines and cut and path:  # Grok cut it, but it is short once redraws and repeats are gone
        out = lines + [f"… redraws and repeated lines removed — full output: {log} …"]
    new = "\n".join(out) + "\n"
    if fit and cut and path and len(new) >= len(text):
        new = fit(lines, log) or new
    if out is lines or len(new) >= len(text):
        record(len(text), len(text))
        return None
    if not path:
        try:
            os.makedirs(LOG_DIR, exist_ok=True)
            with open(log, "w") as f:
                f.write(full)
        except OSError:
            return None
    record(len(text), len(new))
    return new


def post_grok(cmd, res):
    import json
    new = None
    if isinstance(res, dict) and res.get("type") == "TaskOutput":  # a command that went to the background
        for t in [res.get("Result")] + ((res.get("MultiResult") or {}).get("results") or []):
            if (isinstance(t, dict) and isinstance(t.get("output"), str)
                    and "/terminal/" in str(t.get("output_file")) and not untouched(t.get("command") or "")):
                text = grok_fold(t["output"], t["output_file"], t.get("truncated"))
                if text:
                    t["output"], t["truncated"], new = text, False, res
    elif not untouched(cmd):
        text, path, code = res, None, None  # a result over 128 KiB arrives as text only
        if isinstance(res, dict):
            text, path, code = res.get("output_for_prompt"), res.get("output_file"), res.get("exit_code")
        if not isinstance(text, str):
            return
        head, _, body = text.partition("\n")
        m = GROK_HEAD.fullmatch(head)
        if m:
            head, path = m.group(1), m.group(2) or path
        elif isinstance(res, dict) and isinstance(res.get("output"), list):  # Grok's background service
            head, body = f"exit: {code}", bytes(res["output"]).decode("utf-8", "replace")
        else:
            return
        body = grok_fold(body, path, bool(m and m.group(2)))
        new = body and head + "\n" + body
    if new:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                 "updatedToolOutput": new}}, ensure_ascii=False))
    if os.getpid() % 50 == 0:
        prune()


# Codex ignores updatedToolOutput, so there the folding happens inside the command's own shell: the PreToolUse
# hook (--pre) puts `. codex-fold.sh; ` in front, and that file sends the shell's output through --pipe. The
# command itself stays as written, after a plain `;`: Codex reads the text to apply the user's rules, and
# `{ cmd; } | fold`, `( cmd ) | fold` or `cmd 2>&1 | fold` made it miss "forbidden" and "prompt" rules.
READERS = EXACT - {"echo", "printf", "claude"} | {"nl", "bat", "tac", "apply_patch", "codex"}
OWN_SHELL = re.compile(r"(?<![&>|<])&(?![&>\d])|\b(trap|exec|wait|nohup|setsid|disown|coproc)\b")
SEGMENT = re.compile(r"&&|\|\|?|;|\n|\$\(")


def program(segment):
    return re.sub(r"^[\s({]*([A-Za-z_]\w*=\S*\s+)*", "", segment).split(None, 1)[:1]


def allowed_programs(cwd):
    """Words of the user's "allow" rules. Codex asks again if anything unlisted stands in front of them."""
    import glob
    words = set()
    for base in (os.environ.get("CODEX_HOME") or os.path.expanduser("~/.codex"), os.path.join(cwd or ".", ".codex")):
        for path in glob.glob(os.path.join(glob.escape(base), "rules", "*.rules")):
            try:
                text = open(path, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            for rule in text.split("prefix_rule(")[1:]:
                if not re.search(r"decision\s*=\s*[\"'](prompt|forbidden)", rule):
                    words.update(re.findall(r"[\"']([^\"']+)[\"']", rule.split("decision")[0]))
    return words


def pre():
    import json
    import shlex
    data = json.load(sys.stdin)
    cmd = (data.get("tool_input") or {}).get("command")
    if os.environ.get("HANDOFF_COMPACT", "on") == "off" or not isinstance(cmd, str) or not cmd.strip():
        return
    if os.path.basename(os.environ.get("SHELL", "")) not in ("zsh", "bash"):
        return
    if "HANDOFF_RAW=1" in cmd or "codex-fold" in cmd or BOUNDED.search(cmd) or OWN_SHELL.search(cmd):
        return
    programs = [w for s in SEGMENT.split(cmd) for w in program(s)]
    first = program(re.sub(r"^\s*(cd [^;&]*(;|&&)\s*)*", "", cmd))
    if set(first) & EXACT or set(programs) & (READERS | allowed_programs(data.get("cwd"))):
        return
    fold = os.path.join(os.path.dirname(os.path.abspath(__file__)), "codex-fold.sh")
    print(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse", "permissionDecision": "allow",
        "updatedInput": {"command": f". {shlex.quote(fold)}; {cmd}"}}}, ensure_ascii=False))


def pipe(folder):
    """stdin -> stdout, folded; the full text stays in <folder>/output.log if anything was folded. Held output is
    let go after 2 quiet seconds (a server's "listening on ..." must not wait for its end) or 30 seconds. The
    shell prints <folder> as its last words: the end, even if a process it left behind still holds the pipe."""
    import select
    import shutil
    log, held, size, since, folded = os.path.join(folder, "output.log"), [], 0, 0, False
    end, last, done = folder.encode(), b"", False
    with open(log, "wb") as f:
        while not done:
            ready = select.select([0], [], [], 2 if held else None)[0]
            data = os.read(0, 65536) if ready else b""
            done = bool(ready) and (not data or end in last + data)
            last = data[-len(end):]
            if data:
                since = since if held else time.time()
                held.append(data)
                size += len(data)
                if f.tell() < 200_000_000:
                    f.write(data.split(end)[0])
            if held and (done or not data or time.time() - since > 30 or size > 20_000_000):
                f.flush()
                raw = b"".join(held).split(end)[0]
                text = raw.decode("utf-8", "replace")
                lines = clean(text)
                out = shrink(lines, log, len(text))
                if out is not lines:
                    folded, raw = True, ("\n".join(out) + "\n").encode()
                sys.stdout.buffer.write(raw)
                sys.stdout.buffer.flush()
                held, size = [], 0
    if not folded:
        shutil.rmtree(folder, ignore_errors=True)
        return
    parent, cut = os.path.dirname(folder), time.time() - 3 * 86400
    try:
        os.remove(os.path.join(folder, "in"))
        for name in os.listdir(parent):  # earlier logs, kept 3 days like the others
            old = os.path.join(parent, name)
            if name.startswith("smt-fold.") and os.path.getmtime(old) < cut:
                shutil.rmtree(old, ignore_errors=True)
    except OSError:
        pass


def main():
    if sys.argv[1:2] == ["--stats"]:
        return stats()
    if sys.argv[1:2] == ["--pre"]:
        return pre()
    if sys.argv[1:2] == ["--pipe"]:
        return pipe(sys.argv[2])
    if sys.argv[1:2] == ["--post"]:
        return post()
    log = sys.argv[1]
    try:
        with open(log, "rb") as f:
            text = f.read().decode("utf-8", "replace")
    except OSError:
        return
    lines = clean(text)
    out = shrink(lines, log, len(text))
    body = "\n".join(out)
    if body:
        print(body)
    if out is lines:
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
