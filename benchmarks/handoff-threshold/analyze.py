"""python3 analyze.py <config.json> [ends=c1:60] [chains=c2,c3] [arms=N,H50]: tables, the decision rule, and the calculated break-even.
Written before the main run; the three options were added after it stopped at the budget, to compare the same requests in every arm shown."""
import json
import math
import os
import sys

here = os.path.dirname(os.path.abspath(__file__))
cfg = json.load(open(sys.argv[1]))
load = lambda s: [json.loads(x) for x in open(p)] if os.path.exists(p := os.path.join(here, "results", cfg["name"] + s + ".jsonl")) else []
R, G = load(""), {(g["chain"], g["arm"], g["request"], g["project"]): g for g in load("_grades")}
cut = json.load(open(p)) if os.path.exists(p := os.path.join(here, "results", cfg["name"] + "_cut.json")) else {}
OPT = dict(x.split("=") for x in sys.argv[2:])
cut.update((k, int(v)) for k, v in (x.split(":") for x in OPT.get("ends", "").split(",") if x))
ALL = R  # with the steps past a chain's shortened end, which count for no arm
R = [r for r in R if r["request"] + (r["kind"] != "request") <= cut.get(r["chain"], 10**6)]
KEYS, ARMS, MOVE = ("input", "cache_write", "cache_read", "output"), OPT["arms"].split(",") if "arms" in OPT else ["N", *cfg["limits"]], ("note", "start", "ask", "compact")
P = {"sonnet-5-5": {"input": 2.0, "cache_write": 4.0, "cache_read": 0.10, "output": 10.0}, "opus-5-6": {"input": 4.0, "cache_write": 8.0, "cache_read": 0.20, "output": 20.0}}
usd = lambda r, m="sonnet-5-5", keys=KEYS: sum(r[k] * P[m][k] for k in keys) / 1e6
cost = lambda rs: sum(r["cost"] for r in rs)
tok = lambda rs: sum(r[k] for r in rs for k in KEYS)


def table(head, body):
    print("\n| " + " | ".join(head) + " |\n|" + "---|" * len(head))
    for b in body:
        print("| " + " | ".join(f"{x:.4f}" if isinstance(x, float) else str(x) for x in b) + " |")


def path(c, a):
    """The arm's whole conversation: N's rows up to its fork, then its own. fork = last shared request (None: never forked)."""
    n = [r for r in R if r["chain"] == c and r["arm"] == "N"]
    own = [r for r in R if r["chain"] == c and r["arm"] == a]
    if a == "N" or not own:
        return n, None
    f = own[0]["request"]
    return [r for r in n if r["request"] <= f] + own, f


chains = [c for c in cfg["chains"] if any(r["chain"] == c for r in R) and c in OPT.get("chains", c).split(",")]
R = [r for r in R if r["chain"] in chains and r["arm"] in ARMS]
A = {(c, a): path(c, a) for c in chains for a in ARMS}


def grades(c, a):
    out, last, ok = {}, {}, {}
    for r in A[c, a][0]:
        if r["kind"] == "request":
            for p in [r["project"], *r["touched"]]:
                last[p] = G.get((c, r["arm"], r["request"], p), {})
            g = last[r["project"]]
            out[r["request"]] = (g.get("pass"), g.get("all"), all(x.get("all") for x in last.values()))
    return out


Q = {k: grades(*k) for k in A}
for c in chains:
    first = min((f for a in ARMS if (f := A[c, a][1])), default=None)
    body = []
    for a in ARMS:
        rs, f = A[c, a]
        req, mv = [r for r in rs if r["kind"] == "request"], [r for r in rs if r["kind"] in MOVE]
        win = [r for r in rs if first and (r["request"] > first or r["kind"] in MOVE)]
        q = Q[c, a]
        body.append([a, f, len(req), tok(rs), cost(rs), cost(mv), tok(mv), len({(r["request"]) for r in mv}), max(r["context"] or 0 for r in rs), sum(x[0] is True for x in q.values()), sum(x[1] is True for x in q.values()), sum(x[2] is True for x in q.values()),
                     sum(x[0] is None for x in q.values()), cost(win) / max(1, len({r["request"] for r in win if r["kind"] == "request"}))])
    print(f"\n## {c}: {', '.join(cfg['chains'][c])}; first fork after request {first}")
    table(["arm", "forked after", "requests", "tokens", "cost", "of it handoff/compact", "tokens of it", "times", "max context", "passed", "project so far all passed", "chain so far all passed", "ungraded", "cost/request since the first fork"], body)

print("\n## All chains, requests after each chain's first fork")
body, per = [], {}
for a in ARMS:
    k, m, ps, b, w = 0.0, 0, 0, 0, 0
    for c in chains:
        first = min((f for x in ARMS if (f := A[c, x][1])), default=None)
        if first is None:
            continue
        rs = [r for r in A[c, a][0] if r["request"] > first or r["kind"] in MOVE]
        k += cost(rs)
        ns = {r["request"] for r in rs if r["kind"] == "request"}
        m += len(ns)
        ps += sum(Q[c, a][n][0] is True for n in ns)
        b += sum(Q[c, a][n][0] is True and Q[c, "N"].get(n, (None,))[0] is False for n in ns)
        w += sum(Q[c, a][n][0] is False and Q[c, "N"].get(n, (None,))[0] is True for n in ns)
    per[a] = k / max(1, m)
    p1 = sum(math.comb(b + w, i) for i in range(w, b + w + 1)) / 2 ** (b + w)
    worse = a != "N" and (p1 < 0.05 or ps / max(1, m) < body[0][4] / max(1, body[0][1]) - 0.10)
    body.append([a, m, per[a], sum(cost(A[c, a][0]) for c in chains), ps, b, w, p1, "excluded" if worse else ""])
table(["arm", "requests", "cost/request", "cost of the whole chains", "passed", "only arm passed", "only N passed", "p one-sided", "rule"], body)
if len({b[1] for b in body}) == 1:
    ok = [b[0] for b in body if not b[-1]]
    best = min(ok, key=per.get)
    print(f"\nrule: cheapest {best}; against H150 {100 * (per[best] / per['H150'] - 1):+.1f}% ->", "keep 150k" if "H150" in ok and per[best] > 0.95 * per["H150"] else f"choose {best}")
else:
    print("\nrule: the arms are not complete yet")

print("\n## Calculated break-even")
req = [r for r in R if r["kind"] == "request"]
n = [r for r in req if r["arm"] == "N"]
steps = [(b["context"] - a["context"]) for a, b in zip(n, n[1:]) if a["chain"] == b["chain"] and not b["compactions"]]
calls, grow = sum(r["record"]["calls"] for r in n) / len(n), sum(steps) / len(steps)
print(f"N: {calls:.3f} calls and {grow:.0f} tokens of context per request")
body = []
for name, kinds in (("note + new session", ("note", "start")), ("/compact", ("ask", "compact"))):
    mv = [r for r in R if r["kind"] in kinds]
    times = sum(r["kind"] == kinds[-1] for r in mv)
    if not times:
        continue
    ctx = {(r["chain"], r["arm"], r["request"]): r["context"] for r in req}
    big = [r for r in mv if r["kind"] != "start"]
    at = lambda r: ctx.get((r["chain"], r["arm"], r["request"])) or ctx[r["chain"], "N", r["request"]]
    reads = sum(r["cache_read"] for r in big) / sum(at(r) for r in big) * len(big) / times  # how often the old context is read
    after = [r for r in req if r["handoffs"] and r["arm"][0] == ("H" if "note" in kinds else "K")]
    nn = {(r["chain"], r["request"]): r for r in n}
    pairs = [(r, nn[r["chain"], r["request"]]) for r in after if (r["chain"], r["request"]) in nn]
    base = [r["context"] - 0 for r in after if any(m["request"] == r["request"] - 1 and m["arm"] == r["arm"] and m["chain"] == r["chain"] for m in mv)]
    b0 = sum(base) / len(base) - grow if base else 0
    for m in P:
        fixed = (sum(usd(r, m, ("input", "cache_write", "output")) for r in big) + sum(usd(r, m) for r in mv if r["kind"] == "start")) / times
        rd = P[m]["cache_read"] / 1e6
        # work done again after a move: calls and new tokens beyond what N needed for the same requests
        again = sum(usd(a, m, ("input", "cache_write", "output")) - usd(b, m, ("input", "cache_write", "output")) + (a["record"]["calls"] - b["record"]["calls"]) * a["context"] * rd for a, b in pairs) / times
        for label, x in (("", 0), (" + work done again", again)):
            f = lambda t: calls * rd * (b0 + t) / 2 + (fixed + x + reads * rd * t) * grow / (t - b0)
            best = b0 + math.sqrt(max(0, 2 * grow * (fixed + x + reads * rd * b0) / (calls * rd)))
            band = [t for t in range(int(b0 / 1000 + 1) * 1000, 1_000_001, 1000) if f(t) <= 1.05 * f(max(best, b0 + 1000))]
            body.append([name + label, m, round(b0), fixed + x + reads * rd * 150_000, round(best), f"{band[0] // 1000}k-{band[-1] // 1000}k" if band else "", *(f(t) for t in (100_000, 150_000, 200_000))])
table(["way", "prices", "context after", "one move at 150k $", "best size", "within 5% of the best (context part only)", "$/request at 100k", "150k", "200k"], body)
print("$/request here is only what depends on the size: re-reading the context, plus the moves spread over the requests between them.")

print("\n## Checks")
print("steps", len(R), "cost", round(cost(R), 4), "| past a shortened end", len(ALL) - len(R), round(cost(ALL) - cost(R), 4), "| ends", cut, "| errors", [(r["chain"], r["arm"], r["request"], r["kind"], r["error"]) for r in R if r["error"]], "| redone", sum(r["redone"] for r in R), "| blocked", sum(r["blocked"] for r in R),
      "| touched other projects", [(r["chain"], r["arm"], r["request"], r["touched"]) for r in req if r["touched"]], "| outside", sum(r["outside"] for r in R), "| other ports", [(r["chain"], r["arm"], r["request"], r["other_ports"]) for r in R if r["other_ports"]],
      "| port busy", sum(r["port_busy"] for r in R), "| denied changed", sum(r["denied_changed"] for r in R))
print("automatic compactions", [(r["chain"], r["arm"], r["request"], k) for r in R for k in r["compactions"] if k["trigger"] != "manual"])
print("record mismatch outside compactions", [(r["chain"], r["arm"], r["request"], r["kind"]) for r in R if not r["compactions"] and any(r[k] != r["record"][k] for k in KEYS)])
print("list price check, largest difference", max(abs(usd(r) - r["cost"]) for r in R))
print("\nfork: first call of a copied conversation against the original's last call")
for r in R:
    if r["forked"]:
        o = next(x for x in R if x["chain"] == r["chain"] and x["arm"] == "N" and x["request"] == r["request"])
        print(r["chain"], r["arm"], "original", o["context"], "| copy read", r["first_call"]["read"], "wrote", r["first_call"]["write"])
cold = [(r["chain"], r["arm"], r["request"], r["kind"], r["first_call"]) for r in R if r["kind"] == "request" and (r["first_call"]["write"] or 0) > 20000]
print("cold cache at the start of a request", cold)
print("notes", [(r["chain"], r["arm"], r["request"], r["note"]) for r in R if r["kind"] == "note"])
