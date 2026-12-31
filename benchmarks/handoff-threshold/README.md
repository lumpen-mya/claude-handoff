# At what context size should save-my-tokens hand off?

The plugin tells people to write a handoff note and start a new session from 150k tokens on. That number was never measured. Here long
chains of [Web-Bench](https://github.com/bytedance/web-bench) projects run in one conversation, which is copied when it passes 50k, 100k
and 150k, so that every way of going on starts from the same state. Model `claude-sonnet-5-5`, plugin v0.5.5 (`8fe7928`) with the tool
diet on, as arm C of [`../webbench-abc`](../webbench-abc), whose harness, grading and hiding rules are reused.

**Result: 150k stays, on incomplete data.** The main run stopped at its budget on 2026-12-26 before one arm of one chain had run. See Results.

**Earlier automatic compaction (2026-12-31, v0.7.6):** `W<n>` arms set Claude Code's `autoCompactWindow` to n thousand and simply go on. 200,000 (compacts at about 167k) against the default (about 365k), forked at 130k, all three chains, two runs: cost −33.1% (−42 to −22), passed 304 / 299 of 399. Rows, config and `summary.txt` in `results/compact/`, totals `analyze_compact.py`; see [docs/experiments/2026-12-31-v0.7.6.md](../../docs/experiments/2026-12-31-v0.7.6.md).

## Arms

| | When the context has passed | What happens at the end of that request |
|---|---|---|
| N | - | goes on; Claude Code's automatic compaction stays at its default and is recorded if it happens |
| H50, H100, H150 | 50k, 100k, 150k | writes `handoff.md` in the skill's format, then a new session reads it and gets the next request; again at every later passing |
| K150 | 150k | asks for the `/compact <what must survive>` line the plugin recommends, then runs it in the same session; again at every later passing |

**Change, 2026-12-26 10:43, before any fork and before any result was looked at** (approved by the user): H200 was replaced by H50. The pilot's
calculation puts the best size at 40k to 50k, below every planned arm, so without a smaller one the run could only have said "100k or less". The
main run had started at 10:41 with H200; it was stopped after 1 or 2 shared requests per chain, which are kept. Because the first fork is
now at 50k, the comparison below starts there instead of at 100k; the rest of the rule is unchanged.

**Change, 2026-12-26 11:06, before any arm had run a request after its fork** (approved by the user): the last project of c1 (`grid`) and of c2
(`less`) was removed, for every arm alike. Reason: budget. canvas added 119k of context instead of the estimated 48k, and the expected total
rose to $84-95 against the agreed $80. These two were chosen because they are the projects added from other chains (`grid` and `less` also run
in c3) and no arm, N included, had reached them. The run had been stopped at 11:04 with N at request 50, 111 and 75; those requests are kept.

**If the total still threatens to pass $78**, the harness shortens chains by itself (`trim()` in `run.py`, written at the same time): 5 requests at a
time off the end of the chain with the largest final context, the same requests for every arm. It looks only at the expected total, and only once N is
complete. The ends are then in `results/main_cut.json`; steps past them are left out of every table.

## Decision rule (written 2026-12-26, before any main-run result)

1. Cost per request is compared over the same requests in every arm: from the request where N first passed 50k to the chain's end, all chains
   pooled, handoff and compaction cost included. An arm that forks later carries N's shared requests until then. The cost of the whole
   chains is reported next to it.
2. An arm is excluded if it passes clearly fewer of those requests than N: one-sided exact McNemar p < 0.05 on the paired requests, or a
   pass rate more than 10 points lower.
3. Of the rest the cheapest wins. If it is less than 5% cheaper than H150, 150k stays.

"Passed" is the test file of the request alone. Also recorded: whether every request of the project so far passes, and whether everything
of the chain so far passes. Neither changes the decision.

Separately, `analyze.py` calculates the break-even size from recorded values (calls per request, context growth per request, cost of a move,
cache prices) for Sonnet 5.5 and Opus 5.6 prices, to compare with the measurement.

## Results (2026-12-26)

**What is missing.** The run stopped by itself at about $78.5 (pilot included). c2 (130 requests) and c3 (90) are complete in all arms. c1 is complete
to request 60 in N, H50, H100 and H150; **K150 never ran in c1**. `trim()` had already shortened the chains (`results/main_cut.json`: c1 65, c2 130,
c3 90) but could not foresee what H50 cost in c1. So the rule's "all chains, all arms" does not exist; there are two partial views, chosen after the
stop by what was complete. $23 of the spending lies past the compared ends and is in no table.

Cost per request from the request where N first passed 50k, moves included; whole-chain cost next to it.

| | three chains, c1 to request 60 (189 requests) | whole chains | passed | c2 and c3 only (153 requests) | whole chains | passed |
|---|---|---|---|---|---|---|
| N | $0.0724 | $15.68 | 130 | $0.0637 | $11.09 | 111 |
| H50 | $0.1073 | $22.27 | 137 | $0.0496 | $8.94 | 118 |
| H100 | $0.0531 | $12.04 | 118 (p = 0.006, excluded) | $0.0448 | $8.21 | 100 (p = 0.010, excluded) |
| H150 | $0.0600 | $13.33 | 126 | $0.0533 | $9.51 | 108 |
| K150 | not run in c1 | | | $0.0513 | $9.20 | 109 |

**The rule** on three chains: H100 is excluded for fewer passes, H150 is the cheapest of the rest, 150k stays. **On c2 and c3 alone the same rule would
choose H50**, 6.9% cheaper than H150. That view leaves out the one chain where H50 went wrong, so it is not used for the decision.

**How firm this is**
- Moving on at 150k instead of never saved 17% per request, with no clear loss of passes (126 against 130, p = 0.17).
- H100's exclusion is weaker than its p-value. The test treats requests as independent, but a break in a project fails later requests too: 12 of the
  16 requests only N passed are in two projects (`survey` in c2, `sass` in c3), and `sass` also lost 4 in H150 and 6 in K150. H100 was 12% cheaper than H150.
- **The exclusion hangs on one slip.** At request 86 (`survey`) H100 used a variable one line before declaring it (`this.body = body` above
  `const body`), so no question could be created and all 15 requests up to 100 failed; 8 of them N passed. The request before (85) passes, the last
  handoff was 20 requests earlier, and nothing in the slip points to the note. Without those 8, H100 would have 8 against 4 (p = 0.19), would not be
  excluded, and the rule would choose 100k. Dropping them after seeing the result would change the rule, so 150k stays, but 100k is not refuted.
  Checked after the run: the saved sources of requests 86 to 95 were graded again with the same result, so it is not a grading fault.
- Three chains, one run each.

**Why H50 cost so much in c1.** Two canvas requests (21 and 22) asked for the full HTML in the reply. H50's first note, after request 24, wrote that
down as a standing rule for all canvas requests. From then on 14 of its 16 canvas replies pasted whole files (651,000 characters; no other arm had one reply over
4,000), which filled the new session past 50k and caused a handoff after nearly every request. This is one event, but each handoff is a chance for
such a mistake, and smaller limits mean more handoffs. H100's note carried the same wish as "when asked" and did no harm.

**Notes only grow.** The skill adds an addendum per handoff and never shortens. After 20 handoffs the note in c1 was 62 kB; the new session started at
36k of context instead of 11k, and its start cost $0.107 instead of $0.016.

**Calculated against measured.** On c2 and c3 the calculation puts the best size at 52k to 58k (within 5%: about 42k to 76k), with three chains, H50's trouble
included, at 80k to 101k. Opus 5.6 gives the same sizes, since all four prices are double. Measured cost agrees that less than 150k is cheaper, but
H100 beat H50 in every chain. The calculation knows neither passes nor growing notes.

**Checks.** No request ended in an error, no automatic compaction in the compared range (N reached 253k there; once later, in c1 N after request 103, at 368k), nothing written outside the project, list
prices match the CLI's to $0.001. 5 steps cut off by stopping the harness were rolled back and sent again. The plugin's cold-cache warning blocked K150's
first request after the fork in c2 and c3, about 80 minutes after the compaction; it was sent again.

Tables: `results/main_summary_3chains.txt` (`ends=c1:60 arms=N,H50,H100,H150`), `results/main_summary_2chains.txt` (`chains=c2,c3`). These options were added to
`analyze.py` after the stop; the calculation and the rule in it are unchanged.

## Chains

`results/main.json`, drawn once by `draw.py` with seed 20261227 before the pilot was finished. Pool: the 18 validated projects the A/B/C run
did not measure. Six are dealt to each chain; then projects of the other chains are added until the estimated final context reaches 280k
(two projects were removed later, see above; estimate: growth per project in arm C against the size of the reference source, 8 projects). `flex` was used for a crash test of the old
harness, never measured.

## Pilot (2026-12-26, `results/pilot.jsonl`, `results/pilot_summary.txt`)

calculator (20 requests) and svg-solar (first 4), neither in the pool, with the limits lowered to 16k, 20k and 24k (arms H100, H150, K150, H200 then): 121 steps, $3.34 at list price.
Its costs and passes say nothing about the real sizes; it only shows that the parts work.

- A copied conversation read 21784 of the original's 21786 tokens from cache (K150). The H copies read all but 115 to 264 tokens and wrote about
  6.3k new ones, the skill text of the handoff command.
- 17 handoffs: every note had all 7 headings and left the older text untouched. 5 compactions with `/compact` under `-p`, about 21k down to 3k to 5k
  tokens of conversation (the context of the next call is higher: system prompt and tools come on top).
- The harness was killed once on purpose and went on at the same request. Without compaction, the recorded calls add up to the CLI's totals in every step.
- Notes grow by an addendum per handoff, as the skill says: after 12 handoffs one had 172 lines, and reading it cost $0.038 instead of $0.013.

**Calculated from the pilot, the best size is about 40k to 50k, below every arm planned at that time.** Opus 5.6 costs exactly twice Sonnet 5.5 for input,
1h cache writes, cache reads and output, so the calculated size is the same for both unless Opus works differently.

`results/main_estimate.txt` (`estimate.py`): expected contexts, cost and time of the main run.

## How it works

- **Forks.** `claude --resume <N> --fork-session --session-id <new>` on copies of the folder and home. A conversation contains absolute paths
  and its cache depends on them, so all arms of a chain take turns on one live path; the others are parked where the agent cannot read. A new
  copy hands off or compacts at once, while the cache of the original is warm.
- **Cost.** Differences of the conversation's running total, as in the A/B/C run. A forked conversation's total starts with the original's,
  which is subtracted. `/compact` does not appear in the session record or in the result's `usage`, only in that total.
- **Rows** (`results/<name>.jsonl`): one per step. `kind` is `request`, `note`, `start` (the new session reads the note), `ask` (the compact line) or
  `compact`. Requests before a fork are stored once, under N. Grades are in `<name>_grades.jsonl`.
- **The plugin's own 150k notice is off** (`CONTEXT_GUARD=off`) in every arm; the harness decides at the limit and N is never told to stop. The
  note is asked for with `/save-my-tokens:save-my-tokens`, so loading the skill is part of the handoff's cost, as in real use.
- **Interruptions, ports, sandbox** as in the A/B/C run: files, session and plugin state are saved before every step; a step cut off is rolled
  back and sent again. The run stops by itself at $78.50 of list price over all runs, and at a usage limit.

```
python3 run.py setup results/main.json
caffeinate -i -s python3 -u run.py run results/main.json     # same command to continue
python3 analyze.py results/main.json
```

Not committed, in `BENCH_DIR/threshold/<name>` (default `~/agent/bench-work`): conversations, raw results, homes, src after every request.
