"""python3 average.py : no plugin (A) against v0.7.6 (C) over every Web-Bench session measured with the final v0.7.6.

A: the 8 sessions of v0.7.4.jsonl (same day, same machines) and the 17 of v0.7.6-repeats.jsonl.
C: the 8 sessions of v0.7.6-short-output.jsonl and the 21 of v0.7.6-repeats.jsonl.
draw, tailwind, dom, react and styled-components were repeated because they had solved fewer tasks in the first run, so
projects have unequal numbers of sessions: average the sessions of a project first, then add up the 8 projects.
"""
import collections, json, os, random
R = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results")
S = collections.defaultdict(list)  # (project, arm) -> [(tokens, cost, passed), ...]


def load(name, arms):
    rows = collections.defaultdict(list)
    for line in open(os.path.join(R, name)):
        r = json.loads(line)
        if r["arm"] in arms:
            rows[r["project"], r["arm"], r.get("run", 0)].append(r)
    for (p, a, _), v in rows.items():
        assert len(v) == 20, (name, p, a, len(v))
        S[p, a].append((sum(r[k] for r in v for k in ("input", "cache_write", "cache_read", "output")),
                        sum(r["cost"] for r in v), sum(r["passed"] for r in v)))


load("v0.7.4.jsonl", "A")
load("v0.7.6-short-output.jsonl", "C")
load("v0.7.6-repeats.jsonl", "AC")
P = sorted({p for p, _ in S})
mean = {k: [sum(x) / len(v) for x in zip(*v)] for k, v in S.items()}
print("sessions", {a: sum(len(v) for (_, x), v in S.items() if x == a) for a in "AC"})
for p in P:
    a, c = mean[p, "A"], mean[p, "C"]
    print(f"{p:18} A x{len(S[p, 'A'])} C x{len(S[p, 'C'])}  tokens {1 - c[0] / a[0]:6.1%} less  cost {1 - c[1] / a[1]:6.1%} less  passed {a[2]:.1f} / {c[2]:.1f}")


def saved(ps, i):
    return 1 - sum(mean[p, "C"][i] for p in ps) / sum(mean[p, "A"][i] for p in ps)


random.seed(1)
draws = [random.choices(P, k=len(P)) for _ in range(10000)]
for i, name in enumerate(("tokens", "cost")):
    b = sorted(saved(d, i) for d in draws)
    print(f"{name}: {sum(mean[p, 'A'][i] for p in P):,.3f} -> {sum(mean[p, 'C'][i] for p in P):,.3f}, {saved(P, i):.1%} less (95% {b[250]:.1%} to {b[9749]:.1%}, projects resampled)")
print("passed of 160: %.1f -> %.1f" % tuple(sum(mean[p, a][2] for p in P) for a in "AC"))
