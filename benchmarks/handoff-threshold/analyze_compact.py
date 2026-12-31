"""python3 analyze_compact.py [results/compact]: earlier automatic compaction (W200) against Claude Code's default (N).

Same requests, from the point where the conversation was copied (130K) to the end. Requests of one project build on each
other, so passes and cost are also compared by project (sign-flip test, bootstrap of projects)."""
import itertools
import json
import math
import os
import random
import sys

D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "results/compact")
K = ("input", "cache_write", "cache_read", "output")
A = ("N", "W200")
load = lambda name: [json.loads(x) for x in open(os.path.join(D, name))]
P = {}  # (run, chain, project) -> requests, passed N, passed W200, cost N, cost W200, tokens N, tokens W200, only N, only W200
for run in (1, 2):
    R = {(r["chain"], r["arm"], r["request"]): r for r in load(f"run{run}.jsonl")}
    G = {(g["chain"], g["arm"], g["request"], g["project"]): g["pass"] for g in load(f"run{run}_grades.jsonl")}
    for c in sorted({k[0] for k in R}):
        fork = min(n for d, a, n in R if d == c and a != "N")
        end = min(max(n for d, a, n in R if d == c and a == b) for b in A)
        whole = {a: sum(r["cost"] for (d, b, n), r in R.items() if d == c and n <= end and (b == a or b == "N" and n < fork)) for a in A}
        q = [R[c, a, n] for a in A for n in range(fork, end + 1)]
        print(f"run {run} {c}: requests {fork} to {end}, errors {sum(bool(r['error']) for r in q)}, compactions at",
              {a: [(n, round(k["before"] / 1e3)) for n in range(fork, end + 1) for k in R[c, a, n]["compactions"]] for a in A},
              "largest context", {a: max(R[c, a, n]["context"] or 0 for n in range(fork, end + 1)) for a in A},
              "cost of the whole conversation", {a: round(v, 2) for a, v in whole.items()})
        for n in range(fork, end + 1):
            r = [R[c, a, n] for a in A]
            g = [G[c, a, n, r[0]["project"]] for a in A]
            assert None not in g and r[0]["project"] == r[1]["project"]
            x = P.setdefault((run, c, r[0]["project"]), [0] * 9)
            for i, v in enumerate((1, g[0], g[1], r[0]["cost"], r[1]["cost"], *(sum(y[k] for k in K) for y in r), g[0] > g[1], g[1] > g[0])):
                x[i] += v
print()
for k, x in P.items():
    print(f"run {k[0]} {k[1]} {k[2]:17} passed {x[1]:2} {x[2]:2} of {x[0]:2}  cost {x[3]:.2f} {x[4]:.2f}")
print()
rnd = random.Random(1)
for runs in ((1,), (2,), (1, 2)):
    q = [x for k, x in P.items() if k[0] in runs]
    s = [sum(x[i] for x in q) for i in range(9)]
    b = s[7] + s[8]
    mc = sum(math.comb(b, i) for i in range(s[7], b + 1)) / 2 ** b
    v = [x[2] - x[1] for x in q if x[1] != x[2]]
    flip = sum(sum(m * abs(y) for m, y in zip(z, v)) <= sum(v) for z in itertools.product((1, -1), repeat=len(v))) / 2 ** len(v)
    save = lambda p: 1 - sum(x[4] for x in p) / sum(x[3] for x in p)
    boot = sorted(save([rnd.choice(q) for _ in q]) for _ in range(10000))
    print(f"runs {runs}: {s[0]} requests, cost {s[3]:.2f} -> {s[4]:.2f}, saved {100 * save(q):.1f}% ({100 * boot[250]:.0f} to {100 * boot[9750]:.0f}), "
          f"tokens {s[5] / 1e6:.1f}M -> {s[6] / 1e6:.1f}M ({100 * s[6] / s[5] - 100:+.1f}%), passed {s[1]} -> {s[2]} ({100 * (s[2] - s[1]) / s[0]:+.1f} points; "
          f"only N {s[7]}, only W200 {s[8]}, one-sided McNemar p {mc:.3f}; by project p {flip:.3f})")
