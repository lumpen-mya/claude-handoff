"""python3 estimate.py results/main.json: size, cost and time of the main run before it starts, from arm C of the A/B/C run and the pilot."""
import json
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(sys.argv[1]))
C = [r for r in map(json.loads, open(os.path.join(here, "../webbench-abc/results/main.jsonl"))) if r["arm"] == "C"]
RD, CALLS = 0.10e-6, sum(r["record"]["calls"] for r in C) / len(C)
REST = sum(r["cost"] - r["cache_read"] * RD for r in C) / len(C)  # writes and output of a request
SECS, GRADE = sum(r["secs"] for r in C) / len(C), sum(r["grade_secs"] for r in C) / len(C)
AFTER, MOVE, READS, AGAIN, MOVE_SECS = 16_000, 0.065, 3, 0.03, 20  # pilot: context after a move, its cost without re-reading, re-reads, extra work after it


def run(grow, limits, n):
    def go(limit, ctx, i, moved):
        cost = secs = moves = 0
        top = ctx
        while i < n:
            if moved or (limit and ctx > limit):
                cost, secs, moves, ctx, moved = cost + MOVE + AGAIN + READS * RD * ctx, secs + MOVE_SECS, moves + 1, AFTER, False
            cost, secs, ctx, i = cost + REST + CALLS * RD * ctx, secs + SECS, ctx + grow, i + 1
            top = max(top, ctx)
        return cost, secs, moves, top
    out = {"N": go(None, 10_300, 0, False)}
    for a, l in limits.items():
        i = next((k for k in range(1, n) if 10_300 + grow * k > l), n)
        out[a] = go(l, 10_300 + grow * i, i, True) if i < n else (0, 0, 0, 0)
    return out


for scale in (0.8, 1.0, 1.3):
    tot = req = 0
    longest = 0
    for c, ps in cfg["chains"].items():
        n = 20 * len(ps)
        o = run((cfg["estimated_context"][c] - 10_300) / n * scale, cfg["limits"], n)
        tot += sum(x[0] for x in o.values())
        s = sum(x[1] for x in o.values())
        longest = max(longest, s)
        req += s / SECS
        print(f"growth x{scale} {c}: {n} requests, final context of N {o['N'][3]:.0f},", ", ".join(f"{a} ${x[0]:.2f} moves {x[2]}" for a, x in o.items()), f"| {s / 3600:.1f} h")
    print(f"growth x{scale}: total ${tot:.1f}, agent time {longest / 3600:.1f} h, grading {req * GRADE / 3 / 3600:.1f} h in parallel")
