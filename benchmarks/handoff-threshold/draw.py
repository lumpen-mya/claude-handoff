"""Draw the chains once: python3 draw.py results/main.json. Validated projects the A/B/C run did not measure, shuffled with a fixed seed."""
import json
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../webbench-abc"))
from grade import UPSTREAM  # noqa: E402

SEED, CHAINS, OWN = 20261227, 3, 6
TARGET, START = 280_000, 10_300  # wanted context at the end of a chain, context before the first request
here = os.path.dirname(os.path.abspath(__file__))
prev = json.load(open(os.path.join(here, "../webbench-abc/results/projects.json")))
pool = sorted(set(prev["pool"]) - set(prev["picked"]))
assert len(pool) == CHAINS * OWN
rng = random.Random(SEED)
deck = rng.sample(pool, len(pool))
chains = {f"c{i + 1}": deck[i * OWN:(i + 1) * OWN] for i in range(CHAINS)}


def growth(p):
    """Context a project adds in arm C: least squares over the 8 projects of the A/B/C run, on the size of the reference source."""
    ext, n = (".js", ".ts", ".tsx", ".jsx", ".css", ".html", ".vue", ".svelte", ".less", ".scss", ".styl", ".sass"), 0
    for d, _, fs in os.walk(os.path.join(UPSTREAM, p, "src")):
        if "node_modules" not in d and "assets" not in d:
            n += sum(os.path.getsize(os.path.join(d, f)) for f in fs if f.endswith(ext))
    return 0.617 * n + 14284


est = lambda ps: round(START + sum(map(growth, ps)))
used = set()
for c, own in chains.items():  # top up from the other chains' projects, none taken twice
    for p in rng.sample([p for p in pool if p not in own], len(pool) - OWN):
        if est(own) >= TARGET:
            break
        if p not in used:
            own.append(p)
            used.add(p)
if os.path.exists(sys.argv[1]):
    sys.exit(f"{sys.argv[1]} exists: the draw is made once")
json.dump({"name": "main", "seed": SEED, "rule": "shuffle the pool, deal 6 per chain, then add projects of the other chains until the estimated final context reaches 280k", "estimated_context": {c: est(ps) for c, ps in chains.items()},
           "limits": {"H100": 100000, "H150": 150000, "K150": 150000, "H200": 200000}, "chains": chains}, open(sys.argv[1], "w"), indent=1)
print(json.dumps(chains, indent=1))
