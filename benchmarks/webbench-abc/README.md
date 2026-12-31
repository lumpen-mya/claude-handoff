# Web-Bench A/B/C: 20 requests in one session

How many tokens and dollars does save-my-tokens save in a long session? Tasks: [Web-Bench](https://github.com/bytedance/web-bench)
(Apache-2.0, commit `7b31ca2`). Each project's `task-1`..`task-20` are sent in order to one Claude Code session with `--resume`, in three
arms: A no plugin, B plugin with defaults, C plugin with the tool diet on. Model `claude-sonnet-5-5`, plugin v0.5.5 (`8fe7928`).

**Again with v0.7.4 (2026-12-31, arms A and C, Linux):** tokens −16.1%, cost −1.5% (−9 to 12: no clear difference), passed 131 / 135. Rows `results/v0.7.4.jsonl`, totals `analyze_ac.py`; see [docs/experiments/2026-12-31-v0.7.4.md](../../docs/experiments/2026-12-31-v0.7.4.md).

**With Agent left out as well (2026-12-31, the v0.7.6 default, run as v0.7.5 with `BENCH_AGENT=off`, arm C only):** against the arm A rows above tokens −22.2%, cost −3.9% (−12 to +3: no clear difference), passed 131 / 131. Rows `results/v0.7.5-agent-off.jsonl`; see [docs/experiments/2026-12-31-v0.7.6.md](../../docs/experiments/2026-12-31-v0.7.6.md).

**And with the short-output rule (2026-12-31, the v0.7.6 defaults, arm C only):** against the same arm A rows tokens −34.4%, cost −19.6% (16 to 23), passed 131 / 125. Rows `results/v0.7.6-short-output.jsonl`; the first 8 requests of `draw` 8 times with and 8 times without the rule (`BENCH_RULE=off`): `results/v0.7.6-draw-repeats.jsonl`.

**Averaged over 54 sessions (2027-01-01, no plugin against v0.7.6):** tokens −31.3% (28 to 35), cost −17.1% (15 to 20), passed 133.4 / 133.6 of 160. Rows `results/v0.7.6-repeats.jsonl` (`run` counts the sessions of a project), script `average.py`; see [docs/experiments/2027-01-01-medium-long.md](../../docs/experiments/2027-01-01-medium-long.md).

## Main run (2026-12-26, `results/main.jsonl`, all tables in `results/main_summary.txt`)

8 projects x 20 requests x 3 arms, one session per project and arm, Claude Code 2.1.358. All 480 requests finished without a timeout, a
limit or a resend. Costs are list-price estimates reported by the CLI.

| | Passed (of 160) | Tokens | Cost | Tokens saved, mean of projects (95%) | Cost saved, mean of projects (95%) |
|---|---|---|---|---|---|
| A | 130 | 14813852 | $5.426173 | | |
| B | 135 | 14750890 | $5.234876 | -5.3% (-22.5 to 9.9) | -3.2% (-18.7 to 11.4) |
| C | 133 | 9884741 | $4.583316 | 32.2% (24.1 to 38.6) | 13.3% (5.4 to 21.2) |

The interval resamples the 8 projects. With one session per cell, chance differences between sessions are part of it. The largest
context was 114424 tokens, so the plugin's 150k advice never appeared.

## Files

- `validate.py`: grades every candidate's reference `src` twice and draws the 8 projects. `results/validate.jsonl`, `results/projects.json`.
- `run.py`: `setup` makes the three homes; `run <out.jsonl> <requests> <project>...` runs, and continues where it stopped.
- `analyze.py <rows.jsonl>`: the tables, written before the results were known.
- `grade.py`: Playwright grading in a separate checkout. `results/pilot.jsonl`: calculator, first 5 requests, one row per request.

```
caffeinate -i -s uv run --no-project python -u run.py run results/main.jsonl 20 draw svg tailwind dom react form styled-components pull-loading
```

Data that is not committed (raw result JSONs, homes, session records, src after every request) is in `BENCH_DIR`, default
`~/agent/bench-work`; the agent's work folders are in `/Users/Shared/webbench-work/<arm>/<project>`.

## How it is measured

- **Per-request numbers.** In a resumed session the result JSON's `total_cost_usd` and `modelUsage` are running totals of the whole session
  (claude stores them as `cost-state` in the session record). Rows hold the difference to the total right before the request, all models
  included. `record` is the same request summed independently from the session record; the two agreed in all 15 pilot rows.
- **Context** is the size of the last main-conversation call: input + cache read + cache write + output.
- **Pass** (`passed`) is the test file of that request alone. `grade.all` is the stricter upstream rule: init and every request so far.
  The agent is never told. A failing test gets one retry; time limits are the project's own, at least 10 s.
- **Hidden from the agent:** reference `src`, tests, `tasks.jsonl`, upstream git history and the name Web-Bench. A macOS sandbox profile denies
  reading the benchmark's folders, the other arms and `~/.claude`. `outside` counts shell commands that look for them anyway.
- **Ports:** every project and arm has one port for the agent (`PORT`) and one for grading. `other_ports` lists ports the agent used instead.
- **C starts with the tools cut:** its record says the last two sessions used Bash, Edit, Grep and Read (what the sympy runs used), and the
  plugin's own `tool-diet.py apply` writes the deny list. `denied`, `restores` and `kept` record the list and what was given back.
- **Interruptions:** files, session record and plugin state are saved before each request. A request cut off by power loss, a usage limit or
  an API error is rolled back and sent again (`redone`: its cost can be too low, the first try already filled the cache).

## Choice of projects

Candidates: 20 requests, no database (without expressjs, nextjs, nosql, sequelize): 29. The reference `src` had to pass all its tests twice
without a flaky retry: 27 did; angular and svg-solar each had a flaky test. calculator is the pilot, so 8 were drawn from 26 with
`random.Random(20261226)`, before the pilot ran. canvas, pull-loading, threejs and vue were validated again before the draw, because the first
pass gave them 10 s per test instead of their own 30 s.

## Limits

- `--resume` starts a new process per request, so B and C run their session-start hooks 20 times instead of once.
- The plugin suggests `/compact` from 150k tokens on. No session got that far, so that saving is not measured.
- A and B share a cached prompt prefix; C has its own tool list, so C's first session after an hour's pause writes it again.
