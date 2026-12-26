# sympy A/B/C token benchmark

A = no plugin, B = plugin v0.5.5 with defaults, C = plugin with the tool diet on. Sonnet 5.5, `claude -p --output-format json`.

`BENCH_DIR` holds everything that is not committed: `data/sympy.json` (the sympy rows of SWE-bench Verified), `cache/sympy.git`
(bare clone), `py39/` (Python 3.9, mpmath 1.3.0), the three homes, work folders and raw output.

- `grade.py validate`: which tasks can be graded without Docker (`results/validate.jsonl`: 73 of 75).
- `run.py setup`, then `caffeinate -i -s python run.py run results/<name>.jsonl <task ids>`: at most 2 runs at a time, one row
  saved per run.
- `results/pilot.jsonl`: 3 tasks, one run per arm. In C the diet was active only on the third task (it needs 2 earlier sessions).
