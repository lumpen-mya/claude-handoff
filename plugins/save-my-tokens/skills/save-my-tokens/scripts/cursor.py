#!/usr/bin/env python3
"""Hooks for Cursor's agent.

--rules (sessionStart): the short rules of rules/AGENTS.md. The command line does not load rules out of a plugin.

Without an argument (preToolUse): folds long output. Cursor cannot replace a shell result afterwards, so the command is
changed before it runs, as for Codex (compact.py --pre, codex-fold.sh). Only the answer's format differs.
No "permission" in the answer: whether the command may run stays the user's own setting."""
import contextlib
import io
import json
import os
import sys

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)


def rules():
    try:
        with open(os.path.join(HERE, "..", "..", "..", "rules", "AGENTS.md"), encoding="utf-8") as f:
            print(json.dumps({"additional_context": f.read()}, ensure_ascii=False))
    except OSError:
        print("{}")


def fold():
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


if __name__ == "__main__":
    rules() if sys.argv[1:2] == ["--rules"] else fold()
