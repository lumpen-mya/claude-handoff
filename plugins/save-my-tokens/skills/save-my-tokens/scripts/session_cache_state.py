#!/usr/bin/env python3
import json, os, sys
from datetime import datetime, timezone

def size(u):
    return sum(u.get(k) or 0 for k in ('input_tokens', 'cache_read_input_tokens', 'cache_creation_input_tokens'))


def codex_size(d):
    # Codex's session file: one token_count event per request (input_tokens includes the cached part). Right
    # after a compaction input_tokens is 0 and total_tokens holds Codex's own estimate.
    p = d.get('payload')
    if d.get('type') != 'event_msg' or not isinstance(p, dict) or p.get('type') != 'token_count':
        return None
    return (p.get('info') or {}).get('last_token_usage') or None


def grok_state(lines):
    # Grok Build's updates.jsonl: `_meta.totalTokens` is the context after the latest reply; `turn_completed`
    # ends a turn (in the middle of one the idle time counts from the turn before, and nobody asks for it).
    tok = end = None
    for line in reversed(lines):
        if '"totalTokens"' not in line and '"turn_completed"' not in line:
            continue
        try:
            d = json.loads(line)
            p = d['params']
            meta = p.get('_meta') or {}
            tok = tok or meta.get('totalTokens')
            if (not end and p['update'].get('sessionUpdate') == 'turn_completed'
                    and meta.get('cancellationCategory') != 'HookDenied'):  # a prompt the idle notice held is no turn
                end = d['timestamp']
        except (ValueError, KeyError, TypeError, AttributeError):
            continue
        if tok and end:
            break
    if tok:
        print(int(datetime.now(timezone.utc).timestamp() - end) if end else 0, tok, end or 0)


def grok_after_compact(data):
    at = data.rfind(b'"sessionUpdate":"auto_compact_completed"')
    if at >= 0:
        for line in data[data.find(b'\n', at) + 1:].split(b'\n'):
            if b'"totalTokens"' in line:
                try:
                    tok = (json.loads(line)['params'].get('_meta') or {}).get('totalTokens')
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                if tok:
                    print(tok)
                    return


ANTIGRAVITY = ('transcript.jsonl', 'transcript_full.jsonl')


def antigravity_state(lines):
    # Antigravity's transcript: one PLANNER_RESPONSE per request, input_tokens without the cached part. After a
    # compaction (CHECKPOINT) the size is not known until the next answer.
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get('type') == 'CHECKPOINT':
            return
        if d.get('type') == 'PLANNER_RESPONSE' and d.get('input_tokens') is not None and d.get('created_at'):
            t = datetime.fromisoformat(d['created_at'].replace('Z', '+00:00'))
            tok = sum(d.get(k) or 0 for k in ('input_tokens', 'cache_read_tokens', 'output_tokens'))
            print(int((datetime.now(timezone.utc) - t).total_seconds()), tok, d['created_at'])
            return


def antigravity_after_compact(data):
    at = data.rfind(b'"type":"CHECKPOINT"')
    for line in data[data.find(b'\n', at) + 1:].split(b'\n') if at >= 0 else []:
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get('type') == 'PLANNER_RESPONSE' and d.get('input_tokens') is not None:
            print(d['input_tokens'] + (d.get('cache_read_tokens') or 0))
            return


def codex_after_compact(data):
    at = data.rfind(b'"type":"compacted"')
    for line in data[data.find(b'\n', at) + 1:].split(b'\n') if at >= 0 else []:
        if b'"token_count"' not in line:
            continue
        try:
            u = codex_size(json.loads(line))
        except ValueError:
            continue
        if u and u.get('input_tokens'):
            print(u['input_tokens'])
            return


def after_compact(path):
    # Context of the first request after the last compaction: what /compact brings this session back to.
    with open(path, 'rb') as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 64_000_000))
        data = f.read()
    if os.path.basename(path) == 'updates.jsonl':
        return grok_after_compact(data)
    if os.path.basename(path) in ANTIGRAVITY:
        return antigravity_after_compact(data)
    at = data.rfind(b'"subtype":"compact_boundary"')
    if at < 0:
        return codex_after_compact(data)
    for line in data[data.find(b'\n', at) + 1:].split(b'\n'):
        if b'"usage"' not in line:
            continue
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if d.get('type') == 'assistant' and not d.get('isSidechain'):
            tok = size((d.get('message') or {}).get('usage') or {})
            if tok:
                print(tok)
                return


def main():
    if len(sys.argv) > 2 and sys.argv[2] == '--after-compact':
        return after_compact(sys.argv[1]) if os.path.isfile(sys.argv[1]) else None
    if len(sys.argv) < 2 or not os.path.isfile(sys.argv[1]):
        return
    with open(sys.argv[1], 'rb') as f:
        f.seek(0, 2)
        f.seek(max(0, f.tell() - 2_000_000))
        lines = f.read().decode('utf-8', 'ignore').splitlines()
    if os.path.basename(sys.argv[1]) == 'updates.jsonl':
        return grok_state(lines)
    if os.path.basename(sys.argv[1]) in ANTIGRAVITY:
        return antigravity_state(lines)
    for line in reversed(lines):
        try:
            d = json.loads(line)
        except Exception:
            continue
        codex = codex_size(d)
        if not codex and (d.get('type') != 'assistant' or d.get('isSidechain')):
            continue
        u = codex or (d.get('message') or {}).get('usage') or {}
        ts = d.get('timestamp')
        if not u or not ts:
            continue
        tok = (u.get('input_tokens') or u.get('total_tokens') or 0) if codex else size(u)
        t = datetime.fromisoformat(ts.replace('Z', '+00:00'))
        idle = int((datetime.now(timezone.utc) - t).total_seconds())
        print(idle, tok, ts)
        return

main()
