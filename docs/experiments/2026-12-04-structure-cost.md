# 2026-12-04 — Cost of four structures on one small task

Scope: **one run per condition** (two for options A and B), headless Claude Code CLI, Opus 5.5 main, cost from the CLI's own `total_cost_usd` (subagent usage included). Not a controlled study — a first look at cost only.

## Task
A small bug fix in a React Native app: while a consent dialog is open on a home banner, the carousel keeps auto-advancing and the dialog disappears and reappears. Pause the auto-advance while the dialog is open. About 3 source files in the original fix. Each condition ran in its own git worktree from the same parent commit, in parallel, with the same prompt text; `yarn typecheck` could not be used as a check (the baseline already had 2,471 errors).

## Conditions
| Condition | Setup |
|---|---|
| No skill | Opus main alone, skills disabled |
| Skill | Opus main, handoff skill (main works directly) |
| Option A | Opus lead, Sonnet workers allowed, lead writes per-worker scope policies |
| Option B | Horizontal collaboration, 3 role agents (implement, review, research), board files, main relays |
| Option A2 / B2 | Same as A / B plus "read sharing" (main passes what it already read to the lead; or a shared `board/context.md`) |

## Results
| Condition | Cost | Turns | Time | Diff |
|---|---|---|---|---|
| No skill | $0.47 | 18 | 91 s | 2 files +64 −28 |
| Skill | $0.58 | 21 | 111 s | 3 files +103 −57 |
| Option A | $0.86 | 10 | 142 s | 2 files +102 −54 |
| Option A2 (read sharing) | $0.79 | 18 | 125 s | 2 files +63 −26 |
| Option B | $1.05 (Opus 0.75 + Sonnet 0.29) | 16 | 227 s | 2 files +24 −2 |
| Option B2 (read sharing) | $1.17 (Opus 0.99 + Sonnet 0.18) | 3 | 17 s (main only) | 2 files +31 −3 |

## What it shows
- Cost followed the number of participating agents. On a task this small the single-model main was cheapest; the skill added ~23% over no skill (opposite direction to the earlier replays — one run each, noise is large).
- In option A the lead worked alone (the delegation conditions did not hold), so no worker split happened; the lead re-read files the main had already read.
- Subagent first turns cost 7.4–11.5K input tokens while the brief was only 800–960 characters: the fixed part (system prompt, tool definitions, agent body) dominates, not file reads.
- Read sharing cut option B's subagent (Sonnet) cost by ~38% but raised the main's cost (it had to read and write the shared context), net +11%. It saved ~8% in option A (within noise). The shared context file is therefore not used; retest with large files and many agents.
- Hooks verified live: `agent_type`/`agent_id` reach PreToolUse and SubagentStop; a read outside the assigned line range was denied with the allowed range in the reason, and a non-JSON final message was sent back once. In these runs the lead wrote no scope policies, so scope-guard did not fire.

## Not measured
Code quality (only diff size), large tasks, more than 3 agents, repeat runs.
