"""python3 analyze.py results/main.jsonl : totals per arm, paired savings vs. A with bootstrap 95% CI, solved counts."""
import json
import random
import statistics as st
import sys

KINDS = ("input", "cache_write", "cache_read", "output")
rows = [r for r in map(json.loads, open(sys.argv[1])) if r["error"] != "limit"]
R = {(r["task"], r["arm"]): r for r in rows}
tasks = sorted({t for t, _ in R})
tokens = lambda r: sum(r[k] for k in KINDS)
full = [t for t in tasks if all((t, a) in R and R[t, a].get("output") for a in "ABC")]
print(f"tasks {len(tasks)}, with tokens recorded in all three arms {len(full)}")
print("no token record:", [(t, a, R[t, a]["error"]) for t, a in R if not R[t, a].get("output")])
print("ended with an error:", [(t, a, R[t, a]["error"]) for t, a in R if not R[t, a]["ok"]])


def ci(f, n=10000):
    rng = random.Random(1)
    v = sorted(f([rng.choice(full) for _ in full]) for _ in range(n))
    return v[int(n * .025)], v[int(n * .975)]


for a in "ABC":
    x = [R[t, a] for t in full]
    print(a, {k: sum(r[k] for r in x) for k in KINDS}, "total", sum(map(tokens, x)), f"cost ${sum(r['cost'] for r in x):.3f}",
          "solved", sum(R[t, a]["grade"]["resolved"] for t in tasks if (t, a) in R), "of", len(tasks),
          "turns", sum(r["turns"] for r in x), "minutes", round(sum(r["secs"] for r in x) / 60, 1))
for a, b in (("B", "A"), ("C", "A"), ("C", "B")):
    print(f"\n{a} vs {b}  (positive = saved)")
    for name, val in (("tokens", tokens), ("cost", lambda r: r["cost"])):
        s = {t: 1 - val(R[t, a]) / val(R[t, b]) for t in full}
        mean = lambda ts: st.fmean(s[t] for t in ts)
        agg = lambda ts: 1 - sum(val(R[t, a]) for t in ts) / sum(val(R[t, b]) for t in ts)
        lo, hi = min(s, key=s.get), max(s, key=s.get)
        print(f"  {name}: mean of tasks {mean(full):+.1%} (95% {ci(mean)[0]:+.1%} to {ci(mean)[1]:+.1%}), median {st.median(s.values()):+.1%},"
              f" of the total {agg(full):+.1%} (95% {ci(agg)[0]:+.1%} to {ci(agg)[1]:+.1%})")
        print(f"    min {s[lo]:+.1%} ({lo}), max {s[hi]:+.1%} ({hi}), used more in {sum(v < 0 for v in s.values())} of {len(full)};"
              f" saved in total {sum(val(R[t, b]) - val(R[t, a]) for t in full):,.4f}")
    p = [t for t in tasks if (t, a) in R and (t, b) in R]
    g = lambda t, x: R[t, x]["grade"]["resolved"]
    print(f"  solved only by {a}: {[t[-5:] for t in p if g(t, a) and not g(t, b)]}; only by {b}: {[t[-5:] for t in p if g(t, b) and not g(t, a)]}")
