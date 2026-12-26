# Tool diet, default settings, and when to start a fresh session (2026-12-26/27)

Plugin v0.5.5, Claude Sonnet 5.5, list prices. Scripts and raw per-request records: `benchmarks/sympy-abc/`, `benchmarks/webbench-abc/`, `benchmarks/handoff-threshold/`.

## 1. Savings against no plugin

| | Short: SWE-Bench sympy, 70 tasks, one prompt each | Long: Web-Bench, 8 projects × 20 requests in one session |
|---|---|---|
| Diet on, tokens (mean per task/project, 95% CI) | −39% (27–48%) | −32% (24–39%) |
| Diet on, cost | −27% (18–34%) | −13% (5–21%) |
| Default settings, tokens | +14% (−2% to +36%) | +5% (−10% to +23%) |
| Default settings, cost | +9% | +3% (−11% to +19%) |
| Passed: none / default / diet | 54 / 56 / 56 of 70 | 130 / 135 / 133 of 160 |

- The diet was already in effect at the start of every run. After installation it needs two sessions to know which tools to leave out.
- With default settings neither suite shows a saving. That is why Claude now asks whether to turn the diet on.
- The percentage shrinks as a session grows: 47% in requests 1–5, 28% in requests 16–20. The tokens saved per request stay about the same.
- About 98% of the tokens saved in the long suite are cache reads, so cost falls less than tokens.

## 2. When to start a fresh session

Three chains of Web-Bench projects, each continued in one session, diet on in every arm. All arms share one run up to the point where they split, and are compared over the same 189 requests, from the first boundary above 50K tokens. Notes, fresh starts and `/compact` are included in the cost. One run per chain.

| | Cost per request | vs. continuing | Passed |
|---|---|---|---|
| Continue (reached 253K) | $0.072 | | 130/189 |
| Fresh session at 150K | $0.060 | −17% | 126/189 |
| Fresh session at 100K | $0.053 | −27% | 118/189 |
| Fresh session at 50K | $0.107 | +48% | 137/189 |

Two of the chains also ran `/compact` at 150K: −19% against continuing, where a fresh session at 150K gave −16%. The two are equivalent here.

Rule fixed before the results: lowest cost per request, leaving out an arm that passes clearly less than continuing (p < 0.05 or more than 10 points), and keeping 150K when the difference is within 5%. 100K is left out by that rule, 50K costs more, so **150K stays**.

- **100K is not settled.** It was as cheap as or cheaper than 150K in every chain, and 8 of its missed requests follow from a single mistake in one project. This data cannot rank 100K and 150K.
- **50K failed because of one note.** In one chain the note turned an instruction given for two requests ("put the whole HTML in the answer") into a rule for the project, and every later answer repeated the file. In the other two chains 50K cost 22% less than continuing.
- **A note that is only appended to keeps growing:** 62 kB after 20 handoffs, and a fresh session then started at 36K tokens instead of 11K.
- Both note problems are addressed in v0.6.0 (one file per handoff, one-off instructions left out). The switch point has not been measured again since.
- The run stopped at its budget: chains were shortened equally for every arm, judged by total spend only, and `/compact` did not run in the third chain.
