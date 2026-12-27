#!/usr/bin/env python3
import hashlib
import json
import os
import re
import sys
import time

N = int(os.environ.get("LOOP_GUARD_N", "3"))
STATE_DIR = os.path.expanduser("~/.claude/handoffs/state")
ERR = re.compile(r"error|fail|panic|exception|traceback|denied|not found|cannot|unable|"
                 r"no such|invalid|refused|timed? ?out|exit (code|status) [1-9]", re.I)
EXIT = re.compile(r"exit (code|status) [1-9]\d*", re.I)
NUM = re.compile(r"0x[0-9a-f]+|\d+(\.\d+)*")
PATHISH = re.compile(r"(/[\w.@+-]+)+")


def norm(text, limit):
    text = PATHISH.sub("<p>", NUM.sub("<n>", text))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def failed(event, res):
    if not isinstance(res, dict):
        res = {"stderr": str(res or "")}
    out, err = str(res.get("stdout") or ""), str(res.get("stderr") or "")
    lines = [l for l in (err + "\n" + out).splitlines() if l.strip()]
    errs = [l for l in lines if ERR.search(l)]
    hit = next((l for l in errs if not EXIT.fullmatch(l.strip())), errs[0] if errs else "")
    bad = (event == "PostToolUseFailure" or bool(EXIT.search(err + "\n" + out))
           or bool(hit and err.strip() and any(ERR.search(l) for l in err.splitlines())))
    if event == "PostToolUseFailure" and not hit:
        hit = (lines[-1] if lines else str(res.get("error") or ""))
    return bad, hit


def main():
    if os.environ.get("LOOP_GUARD", "on") == "off":
        return
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if data.get("tool_name") not in (None, "Bash", "run_terminal_command", "Shell"):  # the last two: Grok Build
        return
    event = data.get("hook_event_name") or "PostToolUse"
    cmd = str((data.get("tool_input") or {}).get("command") or "")
    cmd = re.sub(r"^\. .*?/codex-fold\.sh'?; ", "", cmd)  # Codex: what compact.py --pre put in front
    res = data.get("tool_response", data.get("error"))
    if "GROK_PLUGIN_ROOT" in os.environ and isinstance(res, dict):
        code = res.get("exit_code")
        res = {"stdout": str(res.get("output_for_prompt") or "").partition("\n")[2],
               "stderr": f"exit code {abs(code)}"} if code else {"backgroundTaskId": res.get("task_id")}
    if not cmd or (isinstance(res, dict) and res.get("backgroundTaskId")):
        return
    sid = re.sub(r"[^\w-]", "_", str(data.get("session_id") or "x"))[:80]
    path = os.path.join(STATE_DIR, f"loop-{sid}.json")
    try:
        state = json.load(open(path))
    except (OSError, ValueError):
        state = {}
    ckey = hashlib.sha1(norm(cmd, 400).encode()).hexdigest()[:12]
    bad, hit = failed(event, res)
    if not bad:
        if ckey in state:
            state.pop(ckey)
            save(path, state)
        return
    sig = hashlib.sha1(norm(hit, 200).encode()).hexdigest()[:12]
    ent = state.get(ckey) or {}
    ent = ent if ent.get("sig") == sig else {"sig": sig, "n": 0, "told": False}
    ent["n"] += 1
    state[ckey] = ent
    tell = ent["n"] >= N and not ent["told"]
    if tell:
        ent["told"] = True
    save(path, state)
    if not tell:
        return
    first = norm(hit, 160) or "(같은 실패)"
    ctx = (f"같은 명령이 같은 오류로 {ent['n']}번 연속 실패했습니다: `{cmd[:120]}` → {first}. "
           "같은 방법을 또 시도하지 말고: (1) 실패 원인을 한 줄로 다시 세우고, (2) 다른 접근을 고르거나, "
           "(3) 같은 수정이 두 번 실패했으면 SKILL.md 규칙 1(a)대로 실패 맥락만 들고 상위 모델에 넘기거나 "
           "사용자에게 막힌 지점을 묻는다.")
    print(json.dumps({"systemMessage": f"같은 실패 {ent['n']}번 반복 — 접근을 바꾸라고 알렸습니다.",
                      "hookSpecificOutput": {"hookEventName": event, "additionalContext": ctx}},
                     ensure_ascii=False))


def save(path, state):
    try:
        os.makedirs(STATE_DIR, exist_ok=True)
        tmp = path + ".tmp"
        with open(tmp, "w") as f:
            json.dump(state, f)
        os.replace(tmp, path)
        if os.getpid() % 50 == 0:
            cut = time.time() - 3 * 86400
            for n in os.listdir(STATE_DIR):
                p = os.path.join(STATE_DIR, n)
                if n.startswith("loop-") and os.path.getmtime(p) < cut:
                    os.remove(p)
    except OSError:
        pass


if __name__ == "__main__":
    try:
        main()
    except Exception:
        pass
