#!/usr/bin/env python3
"""preToolUse hook for Cursor's agent. Cursor cannot replace a shell result afterwards, so the command is changed
before it runs, the way it is done for Codex (compact.py --pre, codex-fold.sh). Only the answer's format differs.
No "permission" in the answer: whether the command may run stays the user's own setting."""
import contextlib
import io
import json
import os
import sys

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def main():
    try:
        import compact
        data = json.load(sys.stdin)
        given, out = data.get("tool_input") or {}, io.StringIO()
        sys.stdin = io.StringIO(json.dumps(data))
        with contextlib.redirect_stdout(out):
            compact.pre()
        new = json.loads(out.getvalue())["hookSpecificOutput"]["updatedInput"]
        print(json.dumps({"updated_input": {**given, **new}}, ensure_ascii=False))
    except Exception:
        print("{}")


main()
