"""Which projects run here and pass all their own tests with the reference src? Then draw the 8 main-run projects.

  python3 validate.py run <out.jsonl>        grade reference src twice per candidate (4 projects at a time), resumable
  python3 validate.py draw <validate.jsonl> <projects.json>    random.Random(SEED).sample over the passing ones
"""
import concurrent.futures as cf
import json
import os
import random
import sys
import time

from grade import UPSTREAM, candidates, grade

SEED, N, PILOT = 20261226, 8, {"calculator"}


def run(out):
    done = {r["project"] for r in map(json.loads, open(out))} if os.path.exists(out) else set()
    todo = [(i, p) for i, p in enumerate(candidates()) if p not in done]

    def one(x):
        i, p = x
        t0 = time.time()
        rs = [grade(p, os.path.join(UPSTREAM, p, "src"), 20, "projects", 41000 + i) for _ in range(2)]
        row = {"project": p, "ok": all(r.get("all") and not r["flaky"] for r in rs), "runs": rs, "secs": round(time.time() - t0, 1)}
        with open(out, "a") as f:
            f.write(json.dumps(row) + "\n")
        print(p, "ok" if row["ok"] else rs, row["secs"], flush=True)
    with cf.ThreadPoolExecutor(4) as ex:
        list(ex.map(one, todo))


def draw(src, out):
    if os.path.exists(out):
        sys.exit(f"{out} exists: the draw is made once")
    rows = {r["project"]: r for r in map(json.loads, open(src))}
    pool = sorted(p for p, r in rows.items() if r["ok"] and p not in PILOT)
    picked = random.Random(SEED).sample(pool, N)
    json.dump({"seed": SEED, "rule": "random.Random(seed).sample(sorted(pool), 8)", "pool": pool,
               "excluded": {p: "pilot" if p in PILOT else "reference src fails or flakes on its own tests" for p in sorted(set(rows) - set(pool))},
               "picked": picked}, open(out, "w"), indent=1)
    print(picked)


if __name__ == "__main__":
    run(sys.argv[2]) if sys.argv[1] == "run" else draw(sys.argv[2], sys.argv[3])
