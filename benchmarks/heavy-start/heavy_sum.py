"""heavy_sum.py <folder> <rep>...: 0.7.6 (c<rep>) against the new rule (d<rep>)"""
import json, sys
J = lambda p: [json.loads(l) for l in open(p)]
T = {"c": 0, "d": 0}
for rep in sys.argv[2:]:
    for a in "cd":
        R = J(f"{sys.argv[1]}/big-{a}{rep}.jsonl"); P = {r["request"]: r for r in J(f"{sys.argv[1]}/big-{a}{rep}_scores.jsonl")}
        cost = sum(r["cost"] for r in R); T[a] += cost
        z = [r["request"] for r in R if r["compactions"]]
        h = [x for r in R for x in r["new_helpers"]]
        print(f"{a}{rep} ${cost:.2f} passed {P[25]['passed']}/{P[25]['of']} requests {len(R)} errors {[r['request'] for r in R if r['error']]} calls {sum(r['calls'] for r in R)} secs {sum(r['secs'] for r in R):.0f}",
              f"\n   compactions {[(r['request'], c['before']) for r in R for c in r['compactions']]}",
              f"\n   answer line kept {sum(r['rule_a'] for r in R)}/25; helper names {len([x for x in h if x[1].startswith('_h_')])}/{len(h)}; whole suite unasked {[r['request'] for r in R if r['whole_suite'] and r['request'] != 25]}; tests changed {[r['request'] for r in R if r['tests_changed']]}; outside {[r['request'] for r in R if r['looked_outside']]}",
              f"\n   tokens { {k: round(sum(r['tokens'][k] for r in R) / 1e6, 2) for k in ('cache_write', 'cache_read', 'output')} }")
print(f"cost d/c {T['d'] / T['c']:.3f}")
