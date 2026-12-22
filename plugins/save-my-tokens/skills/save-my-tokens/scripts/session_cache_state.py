#!/usr/bin/env python3
import json, os, sys
from datetime import datetime, timezone

def main():
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        return
    with open(sys.argv[1], 'rb') as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 2_000_000))
        lines = f.read().decode('utf-8', 'ignore').splitlines()
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except Exception:
            continue
        if d.get('type') != 'assistant' or d.get('isSidechain'):
            continue
        u = (d.get('message') or {}).get('usage') or {}
        ts = d.get('timestamp')
        if not u or not ts:
            continue
        tok = u.get('input_tokens', 0) + u.get('cache_read_input_tokens', 0) + u.get('cache_creation_input_tokens', 0)
        t = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        idle = int((datetime.now(timezone.utc) - t).total_seconds())
        print(idle, tok, ts)
        return

main()
