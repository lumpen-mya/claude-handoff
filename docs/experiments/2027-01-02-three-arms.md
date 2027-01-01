# No plugin, TokenEconomizer and Save My Tokens, measured together (2027-01-02)

Save My Tokens v0.7.8 used fewer tokens than no plugin on short, medium and long work, and fewer than TokenEconomizer on medium and long work. The number of tests passed was about the same in all three.

## Setup

Only the plugin differs: none, [TokenEconomizer](https://github.com/microsoft/TokenEconomizer) `7cdeb26` (0.1.0), Save My Tokens v0.7.8. Same Linux machines at the same time, Claude Code 2.1.358, Sonnet 5.5, same prompts and permissions, a separate home for each.

Both plugins run with their defaults and start as in a repository that is already in daily use, so each leaves out the tools its own rule picked from earlier sessions (16 and 17 tools). TokenEconomizer's own model calls are added to its tokens and cost. The plan, including how to read overlapping intervals, was written before the results. Running three long pairs was decided after the short and medium results and before any long result.

- **Short:** 70 SWE-Bench sympy tasks, one request each, once.
- **Medium:** 8 Web-Bench projects, 20 requests in one conversation each, once.
- **Long:** the jinja library built from its stubs in one conversation of 25 requests, three times.

## Results

| | No plugin | TokenEconomizer | Save My Tokens |
|---|---|---|---|
| Short: tokens / cost | 10.07M / $4.61 | 7.35M / $4.25 | 6.24M / $3.57 |
| Short: solved of 70 | 56 | 57 | 54 |
| Medium: tokens / cost | 13.33M / $4.86 | 12.51M / $5.09 | 9.46M / $4.08 |
| Medium: passed of 160 | 130 | 131 | 131 |
| Long: tokens / cost | 72.91M / $19.40 | 71.76M / $18.59 | 46.30M / $17.79 |
| Long: tests passed of 851, each run | 851, 851, 851 | 851, 851, 851 | 851, 851, 851 |

Difference with its 95% interval (bootstrap over tasks, projects or runs; three runs give only a rough one):

| | | Tokens | Cost |
|---|---|---|---|
| Short | TokenEconomizer against none | −27% (−36 to −18) | −8% (−14 to −2) |
| | Save My Tokens against none | −38% (−51 to −21) | −22% (−34 to −9) |
| | Save My Tokens against TokenEconomizer | −15% (−34 to +7) | −16% (−27 to −3) |
| Medium | TokenEconomizer against none | −6% (−17 to +4) | +5% (−5 to +14) |
| | Save My Tokens against none | −29% (−36 to −22) | −16% (−24 to −9) |
| | Save My Tokens against TokenEconomizer | −24% (−29 to −19) | −20% (−24 to −13) |
| Long | TokenEconomizer against none | −2% (−10 to +16) | −4% (−5 to −3) |
| | Save My Tokens against none | −37% (−42 to −26) | −8% (−15 to −2) |
| | Save My Tokens against TokenEconomizer | −36% (−36 to −35) | −4% (−11 to +4) |

Solved tasks differ within the margin of error: on short work −2 (−7 to +3) against none and −3 (−7 to +1) against TokenEconomizer.

## Limits

- **A rule was forgotten after compaction.** The first long request asks for a fixed last line in every answer. No plugin and TokenEconomizer, which never compacted, kept it in 75 of 75 answers; Save My Tokens in 60 of 75, with the misses in two of its three runs, all at or after a compaction.
- The long token counts leave out the seven requests that wrote Save My Tokens' compaction summaries, about 1.2M tokens. With them the saving is −35%, the figure used in the README and on the page.
- On short work the saving is smaller than the −51% / −32% measured for v0.7.6. Save My Tokens used about the same as then (5.68M / $3.45); the run without a plugin used less (11.69M / $5.06 then).
- One model, one kind of repository per length. In one long run Save My Tokens' session read the test environment's installed packages outside its folder while running the tests.

Rows: `benchmarks/sympy-abc/results/v0.7.8-three-arms.jsonl`, `benchmarks/webbench-abc/results/v0.7.8-three-arms.jsonl`, `benchmarks/heavy-start/results/big-v0.7.8-three-arms.jsonl`. Totals: `python3 benchmarks/three.py <rows>`.
