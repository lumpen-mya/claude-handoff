# v0.7.6: medium work measured again, one whole project (2027-01-01)

The [v0.7.6 runs](2026-12-31-v0.7.6.md) called 20 Web-Bench requests in one session "long". They end below 90K tokens and never compact, so they are called **medium** from now on, and a whole project in one conversation is **long**. Claude Sonnet 5.5, Claude Code 2.1.358, the published v0.7.6 (`3ff6766`).

## Medium: was 131 → 125 a real loss?

Repeated were the five projects in which a request that passed without the plugin had failed with it: `draw` 9 pairs, `tailwind`, `dom`, `react` and `styled-components` 2 pairs each. One pair is 20 requests without and 20 with the plugin, at the same time on the same machine. The rule set before the runs: "it loses tasks" only if `draw` solves fewer with a sign-flip test below p 0.05.

| 17 pairs | No plugin | v0.7.6 | |
|---|---|---|---|
| `draw`, 9 pairs | 136 of 180 | 132 of 180 | −0.44 per session (−1.44 to +0.33), p 0.69 |
| The other four, 8 pairs | 131 of 160 | 132 of 160 | |
| All | 267 of 340 | 264 of 340 | −4 to +1 points, p 0.78 |
| Cost | $10.35 | $8.66 | −16.3% |
| Tokens | | | −30.7% |

No evidence of a loss; one of up to 4 points cannot be ruled out.

**Average of all v0.7.6 sessions.** 25 sessions without the plugin and 29 with it: the first run of all 8 projects, the 17 pairs, and 4 more `tailwind` sessions with the plugin that were the control of another test. The projects have unequal numbers of sessions, so the sessions of a project are averaged first and the 8 projects added up. 95% intervals resample the projects.

| | No plugin | v0.7.6 | |
|---|---|---|---|
| Tokens | 13.63M | 9.36M | **−31.3%** (28.4 to 34.6) |
| Cost | $4.94 | $4.09 | **−17.1%** (15.4 to 19.6) |
| Solved, of 160 | 133.4 | 133.6 | |

`svg`, `form` and `pull-loading` have one session each way. Rows `v0.7.6-repeats.jsonl`, script `average.py` in [benchmarks/webbench-abc](../../benchmarks/webbench-abc).

## Long: one whole project

The Python library jinja from [Commit0](https://github.com/commit-0/commit0): 329 empty functions in 19 files, built in one conversation of 25 requests, both sides at the same time on one machine. One pair.

| | No plugin | v0.7.6 | |
|---|---|---|---|
| Tests passed at the end, of 851 | 851 | 851 | the same |
| Cost | $6.59 | $5.82 | **−12%** |
| Tokens | 22.55M | 15.31M | **−32%** |
| Compactions | 1, at 371K | 2, at 170K and 168K | |
| Answers after the first compaction that end with the line asked for in request 1 | 12 of 12 | 19 of 19 | |
| Time | 1,710 s | 1,701 s | |

Nearly all of the saving is cache reads ($2.19 → $1.46). Output ($2.54 → $2.48) and cache writes ($1.73 → $1.72) stayed the same.

**What this does not show.** One pair has no interval. Both sides passed every test, so a small loss would not show, and jinja is well known, so the model may remember parts of it. Script `big.py`, rows `results/plain-1.jsonl` (`A` no plugin, `C` v0.7.6) in [benchmarks/heavy-start](../../benchmarks/heavy-start).
