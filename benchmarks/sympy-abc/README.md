# sympy A/B/C token benchmark

A = no plugin, B = plugin v0.5.5 with defaults, C = plugin with the tool diet on. Sonnet 5.5, `claude -p --output-format json`.

`BENCH_DIR` holds everything that is not committed: `data/sympy.json` (the sympy rows of SWE-bench Verified), `cache/sympy.git`
(bare clone), `py39/` (Python 3.9, mpmath 1.3.0), the three homes, work folders and raw output.

- `grade.py validate`: which tasks can be graded without Docker (`results/validate.jsonl`: 73 of 75).
- `run.py setup`, then `caffeinate -i -s python run.py run results/<name>.jsonl <task ids>`: at most 2 runs at a time, one row
  saved per run.
- `results/pilot.jsonl`: 3 tasks, one run per arm. In C the diet was active only on the third task (it needs 2 earlier sessions).

**Again with v0.7.4 (2026-12-31, arms A and C, Linux):** tokens −35.1%, cost −19.5%, solved 55 / 54. Rows `results/v0.7.4.jsonl`, repeats of the tasks that differed `results/v0.7.4-repeats.jsonl`, totals `analyze_ac.py`; see [docs/experiments/2026-12-31-v0.7.4.md](../../docs/experiments/2026-12-31-v0.7.4.md).

**With Agent left out as well (2026-12-31, the v0.7.6 default, run as v0.7.5 with `BENCH_AGENT=off`, arm C only):** against the arm A rows above tokens −51.4%, cost −31.8%, solved 55 / 55. Rows `results/v0.7.5-agent-off.jsonl`; see [docs/experiments/2026-12-31-v0.7.6.md](../../docs/experiments/2026-12-31-v0.7.6.md).

**The short-output rule of v0.7.6, with Agent kept (2026-12-31, arm C only):** against v0.7.4 tokens −6.4%, cost −4.1% (−11 to +3: no clear difference), solved 54 / 56. Rows `results/v0.7.6-short-output-agent-kept.jsonl`.

## Main run (2026-12-25, `results/main.jsonl`, summary in `results/main_summary.txt`)

70 tasks (the 73 gradable ones minus the 3 pilot tasks), one run per arm, Claude Code 2.1.358. C started with the diet already
active (24 tools denied in all 70 runs). Costs are list-price estimates reported by the CLI.

| | Solved | Tokens | Cost | Tokens saved, mean of tasks (95%) | Cost saved, mean of tasks (95%) |
|---|---|---|---|---|---|
| A | 54 | 10,440,519 | $4.745 | | |
| B | 56 | 10,439,984 | $4.896 | -13.5% (-35.7 to +1.6) | -8.7% (-19.6 to -0.8) |
| C | 56 | 5,401,529 | $3.279 | +38.9% (+27.4 to +48.0) | +26.7% (+17.7 to +34.1) |

Negative = used more. Nothing is excluded: sympy-22456 cost B 7.3x and C 3.3x the tokens of A. One run per arm, one-prompt
sessions, one library, one model; long sessions are not covered.
