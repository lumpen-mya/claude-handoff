"""python3 three.py <rows.jsonl>...   three arms (A none, T TokenEconomizer, C Save My Tokens): totals, ratios, 95% bootstrap.

Unit of the bootstrap: a task (short) or a project (medium). T's own model calls are added (Haiku 5.5: $0.10 per M input-equivalent tokens).
Units that are not complete in all arms are left out and named.
"""
import collections
import json
import random
import sys

ARMS, KEYS = "ATC", ("input", "cache_write", "cache_read", "output")
U = collections.defaultdict(lambda: {a: [0, 0.0, 0, 0] for a in ARMS})
parts = {a: collections.Counter() for a in ARMS}
over = collections.Counter()
for f in sys.argv[1:]:
    for r in map(json.loads, open(f)):
        if r.get("error") == "limit":
            continue
        u = U[r.get("task") if "project" not in r else r["project"]] if "rep" not in r else U[r["rep"]]
        t, o = r.get("tokens") or r, r.get("overhead") or {}
        x = u[r["arm"]]
        x[0] += sum(t.get(k) or 0 for k in KEYS) + o.get("tokens", 0)
        x[1] += (r.get("cost") or 0) + o.get("tokens", 0) * 1e-7
        x[2] += bool(r["grade"]["resolved"] if "resolved" in (r.get("grade") or {}) else r.get("passed"))
        x[3] += 1
        parts[r["arm"]].update({k: t.get(k) or 0 for k in KEYS})
        over.update({"calls": o.get("calls", 0), "tokens": o.get("tokens", 0)} if r["arm"] == "T" else {})
n = max(x[3] for u in U.values() for x in u.values())
bad = [k for k, u in U.items() if any(u[a][3] != n for a in ARMS)]
L = [u for k, u in U.items() if k not in bad]
print("units", len(L), "rows per unit and arm", n, "left out", bad, "| T's own calls", dict(over))
s = lambda l, a, i: sum(u[a][i] for u in l)
for a in ARMS:
    print(a, f"tokens {s(L, a, 0) / 1e6:.2f}M cost ${s(L, a, 1):.2f} passed {s(L, a, 2)}/{s(L, a, 3)}", {k: round(v / 1e6, 3) for k, v in parts[a].items()})
R = random.Random(1)
B = [R.choices(L, k=len(L)) for _ in range(10000)]
for a, b in (("T", "A"), ("C", "A"), ("C", "T")):
    for i, name in ((0, "tokens"), (1, "cost")):
        v = sorted(s(l, a, i) / s(l, b, i) - 1 for l in B)
        print(f"{a} against {b} {name}: {s(L, a, i) / s(L, b, i) - 1:+.1%}  95% {v[250]:+.1%} to {v[9749]:+.1%}")
    d = sorted((s(l, a, 2) - s(l, b, 2)) for l in B)
    print(f"{a} against {b} passed: {s(L, a, 2) - s(L, b, 2):+d}  95% {d[250]:+d} to {d[9749]:+d}")
