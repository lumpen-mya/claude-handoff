#!/usr/bin/env python3
"""At task end remove the scope policies (<agent_type>.json) and the .state counters. Keeps format.json."""
import glob, os

BASE = os.environ.get("SCOPE_GUARD_DIR") or os.path.expanduser("~/.claude/handoffs/scope")
n = 0
for f in glob.glob(os.path.join(BASE, "*.json")) + glob.glob(os.path.join(BASE, ".state", "*")):
    if os.path.basename(f) != "format.json":
        os.remove(f)
        n += 1
print(f"removed {n}")
