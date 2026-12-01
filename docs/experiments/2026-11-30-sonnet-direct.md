# 2026-11-30 — Who should do the work: Sonnet main, a lead, or Opus?

Scope: **30 paired runs per size** (final round), headless Claude Code CLI, cost estimated from tokens × official prices (Opus 5.5 $4/$20, Sonnet 5.5 $2/$10 per MTok; 1h cache write ×2, cache read ×0.05), subagents included. Cache TTL fixed at 1 hour for every agent. Quality = hidden tests (implementation) or graded answers (investigation). Baseline = **Opus 5.5 solo** on the same rep, run order randomised.

## Tasks
| Cell | What | Graded by |
|---|---|---|
| Impl L / M / H | Date-utility modules in a TypeScript monorepo: 1 / 3 / 5 modules from a written spec | hidden vitest files + typecheck + existing tests |
| Long session | 7 requests in one conversation, each adding or changing a module | cumulative hidden tests after each turn |
| Investigation L / M / H | Read-only questions over the codebase (no edits) | answer key |
| Large (1 run each) | All 7 module requests in one message (38 hidden tests) | hidden tests |

## Pipeline
1. **Screen** (1 run per cell): ~15 structures — Opus lead, Sonnet lead, Explore scouts, lead hiring its own workers, plan-split, fork, effort low (+ high retry), `omitClaudeMd`, RTK off, rule variants. Any candidate more expensive than Opus solo on the same rep even once, or with lower quality, was dropped.
2. **Rule adjustments** one at a time from the rules then in force.
3. **Final**: 3 candidates × 7 cells × 30 pairs (`solo`, `rule-sonnet-wide`, `main-direct`), then a verification of the adopted rule (`rule-final`) and one large-task run per condition.

## Final results (cost ratio vs Opus solo, geometric mean; all pairs cheaper unless marked)
| Cell | Sonnet main direct | Rules: direct ≤3 files + Sonnet lead | + Opus lead for branch-heavy specs |
|---|---|---|---|
| Impl L | ×0.54 · 30/30 | ×0.60 · 30/30 | ×0.61 · 10/10 |
| Impl M | ×0.48 · 30/30 | ×0.78 · 30/30 | **×1.52** · 10/10 |
| Impl H | ×0.44 · 30/30 | ×0.68 · **17/30** | **×1.38** · 30/30 |
| Long session | ×0.38 · 30/30 | ×0.42 · 30/30 | ×0.45 · 10/10 |
| Investigation L/M/H | ×0.53–0.63 · 89/90 | ×0.55–0.68 · 90/90 | ×0.62–0.68 · 30/30 |
| Time | ×0.58–0.78 | ×0.62–0.91 | longer on M/H |

Opus solo quality was 30/30 everywhere. The 13 failures on Impl H were all the same hidden test — a `null` result for empty input — missed by the **Sonnet lead**; the same model working directly never missed it. Earlier (v0.3.3, Swift task) a Sonnet *worker* missed an empty-input case the same way. Edge cases get lost in the hand-off.

## Large single request (1 run each, 38/38 for all)
| Condition | Cost | vs plain Opus | Context written | Output |
|---|---|---|---|---|
| Plain Opus (no global rules, no RTK hook; 1h cache only) | $0.98 | ×1.00 | 70K | 16.9K |
| Opus + global token rules + RTK | $0.87 | ×0.89 | 69K | 12.5K |
| Opus + all rules, working directly | $0.75 | ×0.77 | 49K | 13.5K |
| Opus main + Opus lead | $1.39 | ×1.42 | 112K | – |
| Sonnet main → Opus lead | $0.90 | ×0.92 | 101K | – |
| Sonnet main direct | $0.41 | ×0.42 | 71K | – |

## Dropped in screening (more expensive than solo at least once, or lower quality)
Opus lead (fixed), Explore scout in front of a lead, lead hiring its own workers, plan-split, fork subagent, effort low (+ high retry), `omitClaudeMd`, RTK off (+24–53%), a helper for investigation (≈ solo cost, slower).

## What we changed (v0.3.5)
- The Sonnet main session does implementation, investigation and fixes itself, any size.
- Opus only after the same fix fails twice (Opus lead with the failure context), on the user's request, or for an ambiguous/design-heavy request the user agrees to. No `/model` switch mid-session.
- A lead only with a stated reason (`리드 사유:`), enforced by `scripts/lead-gate.sh`.
- Session rules: one task per session; fresh session at a boundary with a large context or after an idle hour (`scripts/idle-cache-guard.sh`).

## Limits
- One codebase, one kind of task (spec-clear utility modules and read-only questions). Not measured: ambiguous or design-heavy requests, UI work, changes spanning two repositories.
- The large-request rows are one run each; run-to-run cost varied up to ~2× in earlier rounds.
- Prices are list-price estimates; subscription usage may differ.
- Runs hit an organisation spend limit mid-way; missing runs were refilled later on the same commit.

## Real-use replay (added 2026-11-30 evening)
One real working session (30 user requests, web + mobile repos, Zeplin design links, attached screenshots) replayed request by request in **one conversation**, from the same start commits, Opus 5.5 main in both arms. Push, emulator, package installs and `gh` were denied in both; clones had no refs past the start commit (a first attempt leaked the original result commits through `origin/dev` and was discarded).

| Arm | Cost | Time | Calls | Cache read | Output | Result |
|---|---|---|---|---|---|---|
| Opus, no rules (no global rules, no RTK, no skill) | $18.62 | 33 min | 292 | 62.4M | 158K | 4 web + 1 mobile commits, typecheck ok, 1136/1136 tests |
| Opus + all rules | **$14.72 (×0.79)** | 29 min | 246 | 46.5M | 143K | same features, typecheck ok, 1138/1138 tests |
| Opus + all rules, fresh session after the 2 task boundaries (handoff note) | **$12.46 (×0.67)** | 31 min | 251 (3 sessions) | 31.0M | 150K | same features, typecheck ok, 1135/1135 tests |

Takeaway: the in-session rules saved 21% and handing off at task boundaries another 15%; the rules help on whatever model the user picks, so v0.3.5 no longer pins the main model. One replay; no idle gaps between requests (the idle-hour rule is not reflected); emulator/screen-check requests could not run in either arm.

## Real-use replay, 15 runs (2026-12-01)
Same replay as above, all three arms run side by side per rep (rep 1 = the first run). Stopped after 18 reps at the user's request; reps 16–18 dropped (no-plugin arm lost its login).

| Arm | Mean cost | Mean time | Quality |
|---|---|---|---|
| No plugin | $18.90 | 35.3 min | 15/15 |
| Plugin, one session | $15.90 | 30.5 min | 15/15 |
| Plugin + fresh session at each boundary | $13.85 | 34.2 min | 15/15 |

| Paired ratio | Cost (95% CI) | Cheaper reps | Sign p |
|---|---|---|---|
| one session / none | ×0.84 (0.73–0.96) | 10/15 | 0.30 |
| boundary / none | ×0.74 (0.63–0.86) | 13/15 | 0.007 |
| boundary / one session | ×0.88 (0.75–1.01) | 9/15 | 0.61 |

### Completion audit (2026-12-01)
Checking each run's final patch for the six requested features showed one request (remove a feature switch across the web and mobile repos) was skipped in some runs — the model asked a scoping question instead of implementing, and the replay moved on. Typecheck/tests did not catch this.

| Arm | All work done | Skipped in reps | Mean cost (completed) |
|---|---|---|---|
| No plugin | 13/15 | 5, 13 | $19.85 |
| Plugin, one session | 11/15 | 6, 7, 9, 13 | $17.12 |
| Plugin + fresh session at each boundary | 15/15 | – | $13.85 |

Paired on completed runs only: boundary / none ×0.68 (0.59–0.78, 13/13); one session / none ×0.84 (0.71–0.98, 6/10); boundary / one session ×0.78 (0.67–0.90, 9/11). These replace the ratios in the table above.
