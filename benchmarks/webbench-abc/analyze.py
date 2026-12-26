"""python3 analyze.py <rows.jsonl>: tables of the main run. Exact sums, no rounding of tokens; costs are summed as decimals."""
import json
import random
import sys
from decimal import Decimal

ARMS, KEYS = "ABC", ("input", "cache_write", "cache_read", "output")
rows = [json.loads(x, parse_float=Decimal) for x in open(sys.argv[1])]
ids = [(r["project"], r["arm"], r["request"]) for r in rows]
assert len(ids) == len(set(ids)), "duplicate rows"
projects = list(dict.fromkeys(r["project"] for r in rows))
print("rows", len(rows), "missing", [(p, a, n) for p in projects for a in ARMS for n in range(1, 21) if (p, a, n) not in set(ids)])
tok = lambda r: sum(r[k] for k in KEYS)
pick = lambda **k: [r for r in rows if all(r[x] == v for x, v in k.items())]
cost = lambda rs: sum((Decimal(r["cost"]) for r in rs), Decimal(0))
passed = lambda rs: sum(r["passed"] is True for r in rs)


def table(head, body):
    print("\n| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for b in body:
        print("| " + " | ".join(map(str, b)) + " |")


table(["arm", *KEYS, "total", "cost", "passed", "passed_all", "ungraded", "secs", "grade_secs"],
      [[a, *(sum(r[k] for r in pick(arm=a)) for k in KEYS), sum(map(tok, pick(arm=a))), cost(pick(arm=a)), passed(pick(arm=a)),
        sum(r["grade"].get("all") is True for r in pick(arm=a)), sum(r["passed"] is None for r in pick(arm=a)),
        sum(r["secs"] for r in pick(arm=a)), sum(r["grade_secs"] for r in pick(arm=a))] for a in ARMS])
body = [[p, *(sum(map(tok, pick(project=p, arm=a))) for a in ARMS), *(cost(pick(project=p, arm=a)) for a in ARMS), *(passed(pick(project=p, arm=a)) for a in ARMS)] for p in projects]
table(["project", *(f"{k} {a}" for k in ("tokens", "cost", "passed") for a in ARMS)], body + [["sum", *(sum(c) for c in list(zip(*body))[1:])]])
body = [[n, *(sum(map(tok, pick(request=n, arm=a))) for a in ARMS)] for n in range(1, 21)]
table(["request", *ARMS], body + [["sum", *(sum(c) for c in list(zip(*body))[1:])]])

print("\nsaving vs A, mean of projects, 95% project bootstrap (100000 resamples, seed 1, percentile)")
for name, f in (("tokens", lambda rs: sum(map(tok, rs))), ("cost", cost)):
    for a in "BC":
        s = [100 * (1 - float(f(pick(project=p, arm=a))) / float(f(pick(project=p, arm="A")))) for p in projects]
        rng = random.Random(1)
        m = sorted(sum(rng.choices(s, k=len(s))) / len(s) for _ in range(100000))
        print(name, a, "mean", sum(s) / len(s), "95%", [m[2500], m[97499]], dict(zip(projects, s)))
print()
for a in ARMS:
    rs = pick(arm=a)
    top = max(rs, key=lambda r: r["context"] or 0)
    print(a, "max context", top["context"], top["project"], top["request"], "| timeouts", sum(r["error"] == "timeout" for r in rs), "| other errors", [(r["project"], r["request"], r["error"]) for r in rs if r["error"] not in (None, "timeout")],
          "| redone", sum(r["redone"] for r in rs), "| blocked", sum(r["blocked"] for r in rs), "| restores", sum(r.get("restores", 0) for r in rs),
          "| kept", sorted({(r["project"], t) for r in rs for t in r.get("kept") or []}), "| other ports", [(r["project"], r["request"], r["other_ports"]) for r in rs if r["other_ports"]],
          "| port busy", sum(r["port_busy"] for r in rs), "| outside", sum(r["outside"] for r in rs), "| left running", sum(r["left_running"] for r in rs),
          "| sources", sorted({r["source"] for r in rs}), "| models", sorted({m for r in rs for m in r["models"] or {}}),
          "| record mismatch", [(r["project"], r["request"]) for r in rs if any(r[k] != r["record"][k] for k in KEYS)], "| denied sizes", sorted({len(r["denied"]) for r in rs if "denied" in r}))
