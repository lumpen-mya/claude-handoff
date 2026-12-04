---
name: handoff
description: Keep sessions cheap — the main session does the work itself, a lead subagent only with a stated reason, and a structured handoff note at every task boundary starts a fresh session. Use on /handoff, "hand this off", "start a fresh session", "compact and continue", when starting a multi-step task, or when a finished task leaves a long conversation.
---

# handoff — main session works directly, leads only with a reason, notes carry the state

Evidence, measurements and the full delegation rules (v0.3.8 text): `reference-full-v0.3.8.md` (read only when needed). Token principles and sources: `reference.md`.
One-line basis: every call re-sends the whole session and ~80% of its growth is command output, screenshots and lookups → keep tool results small and start a fresh session at task boundaries. Real-use replay (15 runs): rules ×0.84, plus a fresh session at each boundary ×0.68 of no-plugin cost, same results. Main working directly ×0.38–0.63 (Sonnet); handing to a lead ×0.6–1.5.

## Roles
| Role | Agent | Model | Does |
|---|---|---|---|
| Main | the session the user talks to | whatever the user picked | Implementation, investigation and fixes of any size, directly |
| Lead | `handoff-lead` | inherit; Opus after a smaller-model main failed; Fable only for special work | Only with `리드 사유:` (see rule 2). Works alone by default; splits into worker briefs only if delegation conditions (D2) hold |
| Worker | `handoff-worker-opus` / `handoff-worker` / `handoff-worker-haiku` | large / mid / small | Modules a lead delegated (many empty/boundary/undo branches / ordinary / one- or two-line edits) |
| Reviewer | `handoff-reviewer` | large | Only before a high-risk merge or push (2+ branches, shared/production deploy, security, permissions, payments, data migrations). Never edits code |
| Helper | `handoff-helper` | small | Summaries, comparisons, screenshot checks, wording swaps inside a named range, log cause candidates, merging non-overlapping branches |
| Runner | `handoff-runner` | small | The same fixed commands repeated (>3 tool calls), checkable by numbers. No judgment or edits. Main may call it directly with a ≤3-line instruction |

- Models are tier aliases (opus/sonnet/haiku), always the latest of that tier. Agents carry a `tools:` allowlist: first subagent turn ~55K → ~11K input tokens (n=1).
- A project may define its own agents for the same roles; use those when they exist.

## Rules for the main session
1. **Work directly.** Going up a model only applies when the main model is a smaller one: (a) the same fix failed twice → Opus lead with just the failure context, (b) the user asks → fresh session on that model, (c) ambiguous or design-heavy → propose in one line and let the user decide (no automatic switch). Never `/model`-switch mid-session (cache breaks). Keep tool results small (narrow reads, big output to a file).
2. **A lead only with a reason.** Put `리드 사유: parallel (user approved) | long job 30min+ | user request | Opus after main failed` in the prompt; `scripts/lead-gate.sh` (PreToolUse hook) denies lead calls without it. Pass the user's request near-verbatim + the task folder. The main never writes briefs, splits work or picks worker tiers; the lead records its delegation decision in `delegation.md` (D4).
   - **Parallel leads (optional, unverified):** never automatic. The main proposes it, noting 2–3× cost and no time saved (n=1), and uses it only after approval. Only for already-separate scopes (different sub-repos / disjoint files), one task folder per lead with `Scope:` in `request.md`, same-repo leads in separate worktrees (2+ branches → reviewer before merging). Shared files (stores, i18n, shared types, routing, package.json, lock files) stay out of parallel work. Max 3 leads; workers + helpers ≤4 across all leads; emulator/Metro one lead at a time.
3. **Pass paths, not content.** Relay a lead's or worker's report as result path + 3 lines at most; never re-summarise. A repeated completion notice gets no answer.
4. **No polling.** After starting an agent do not repeatedly query its status (the app sends completion notices). Headless: wait once (≤5 min), report one line.
5. **Answer concisely**: conclusion and key points; tables/background only on request.
6. **One task = one title.** A request outside it becomes a new task folder (and a new session if the conversation is long).
7. Subagents cannot start subagents: when a lead delegates, the main starts each worker in the briefs' order and relays lead↔worker messages with SendMessage. It does not read briefs, sources or logs itself.
8. **Connectors off by default.** Turn one on with `set_session_connector_enabled` when a request needs it, use it from the main, turn it off after.
9. **Run light.**
   - Fast mode off, effort medium (raise only for hard design/debugging, then back). Do not pass `effort` to subagents. Change only at a task boundary.
   - `scripts/context-size-guard.sh` (UserPromptSubmit, warn only): notice at 150K tokens, again every +50K. On the notice finish the task, and at its boundary write the note and move to a fresh session. Never compact or switch mid-task. `CONTEXT_GUARD=off` silences it.
   - At the start of a task, if the tool/skill list is long, name what the task won't need and suggest turning it off next session. Never change them mid-session.
   - Keep global `CLAUDE.md` short; long procedures and history go to the skill or reference. Propose trims; edit only with the user's OK.

## Enforcement hooks (`agent_type`/`agent_id` verified present in PreToolUse and SubagentStop input, 2026-12-04)
- `scripts/scope-guard.py` (PreToolUse): restricts subagents only when `~/.claude/handoffs/scope/<agent_type>.json` exists (main session and agents without a policy pass). Keys: `root`, `read` (allowed paths with optional `from`/`to` line range; Read must pass offset+limit inside it), `deny_read` (globs), `write` (allowed globs), `bash:"deny"`, `max_denials` (default 2 — after that the reason becomes "stop and report it under Blocked"). Denials are counted in `scope/.state/<agent_id>.n`. `SCOPE_GUARD_DIR` overrides the folder.
- `scripts/format-guard.py` (SubagentStop): `scope/format.json` maps `{"<agent_type>":"json|diff"}`; a wrong final message is sent back at most 2 times. Off unless the file exists.
- Agent definitions carry `maxTurns`: runner 15, helper 25, reviewer 30, worker-haiku 20, worker and worker-opus 40 (lead none).
- Policies are per task: clear them at the end with `python3 scripts/scope-clear.py` (keeps `format.json`). Same-type workers in parallel would share a policy — run them one after another.

## Option modes (default is the single-model main above; only on the user's request; both unmeasured at scale)
- **Option A — Opus lead, Sonnet workers:** the main calls `handoff-lead` with Agent `model: opus` and `리드 사유: user request (option A)`. The lead fixes locations and ranges, writes per-worker `scope/<worker>.json` (read line ranges, write files, `bash:deny`, `max_denials:2`) and the briefs; workers are `handoff-worker` (Sonnet) only and stay inside their range. Clear the policies at the end. **Read sharing:** the main passes what it already read (files, line ranges, key excerpts) in the lead prompt; the lead does not re-read it and puts `file:line` plus the needed excerpt into each brief's "where" (the worker reads only the files it will edit, once).
- **Option B — horizontal collaboration (default 3 agents, the user may set the number, e.g. "5 agents"; tokens grow roughly with the square of the count):** role agents each write only their own `board/<role>.md` section (enforced with scope `write`), read the others, and agree by conversation. Subagents cannot message each other, so the main relays with SendMessage, max 3 rounds, outcome in `board/decision.md`. The count is an instruction, not hook-enforced; a user-given number overrides the usual "workers + helpers ≤4". Shared context files (`board/context.md`) are not used — in a small task the cost of writing them outweighed the savings (+11%, one run, 2026-12-04); retest on large files with many agents before adopting.

## Workflow
1. Open a task folder `~/.claude/handoffs/tasks/YYYY-MM-DD-<slug>/` for the request, results and `handoff.md`.
2. Default: the main implements, verifies and commits. When a lead is used, follow-ups go to the same lead by SendMessage.
3. The lead works alone, then writes `result-<N>-<slug>.md` and returns the path + 3 lines. When delegating it writes `delegation.md`, `plan.md`, one interface per module and six-item briefs (who / what / when / where / why / how + a spec checklist), returns the brief paths in order, checks each worker's result table and runs that module's tests before the next one; missing items go back to the same worker.
4. D2 (delegate only if at least two): 3+ large independent tracks · lead context likely >300K · lead alone would take >30 min (saves time, costs ~8% more); or the user asks for speed/parallel work with 2+ tracks. One condition alone → do not delegate. Workers + helpers ≤4, each worker stages only its own files (`git add <paths>`, never `-A`). Full rules (C2, C3, C5, C6, C8–C18) are in the lead and worker agents.
5. Ask the user what the lead could not resolve; agents must not guess. Report once per completion as path + 3 lines, marking anything unverified.
6. Verify: if the lead worked alone, its own test run is the check; if it delegated, run the full build/tests once after all bundles are done.
7. Things the user must see (screenshots, rendered pages) are saved in the task folder by the subagent; the main only gives the path.
8. At the end write the handoff note as `handoff.md`; the next task starts from that note only.

## Results
`result-<N>-<slug>.md` starts with a fixed block; the main and later agents read only this block:
```
Done: (3 lines max — include commit hashes)
Next: (3 lines max — hand-offs, unverified items)
Blocked: (or "none")
```
A `## Details` section is optional (verify numbers, worker checklist table, out-of-scope findings, log/screenshot paths). Never paste or read large results (logs, diffs) whole; keep them in a file and read the tail or the error lines.

## Continuing and replacing an agent
- Follow-up work in the same project goes to the same agent by SendMessage (what it read is reused; input ×0.88, small test). A replaced or failed agent writes `takeover-<N>.md` (≤40 lines: Done / Next / Blocked / up to 10 `file:line` pointers).
- A runner or helper outside its conditions or on failure changes nothing, writes it under Blocked and returns; the main reruns one tier up (runner → helper → lead). A worker that runs out of questions reports 「누락」 (missing); the lead fills the interface and re-briefs.

## Handoff note (at a task boundary)
Only at a boundary — compacting mid-task breaks prompt caching and can raise real cost.
- **One task per session; hand off at every boundary** (work committed, or the user moves on), regardless of context size. Replay of a real 30-request session (15 paired runs, counting runs that finished every request): no plugin $19.85, plugin in one session $17.12 (×0.84), plugin + fresh session per boundary **$13.85 (×0.68)**.
- **Idle >1 hour → fresh session.** The cache has expired and continuing rewrites the whole context at the 1h write price (~40× a cache read; 100K ≈ $0.80 on Opus vs $0.02). `/compact` also reads the context once. Keep the note current before stepping away. `scripts/idle-cache-guard.sh` (UserPromptSubmit) blocks the first prompt once after 60 min idle with 100K+ tokens (resend to pass; skipped while a background task runs or while `~/.claude/idle-guard-hold/<session_id>` (or `all`) holds a future epoch). `scripts/session_cache_state.py <transcript>` prints idle seconds, context tokens and last reply time.
- Do not change model, tools, MCP connectors, settings or CLAUDE.md mid-session (cache prefix breaks). Tool results are re-read every later turn: shrinking them comes first, short answers second.
- **Output folding (built in).** A PostToolUse hook on Bash (`scripts/compact.py --post`) changes only what Claude reads via `updatedToolOutput`; the command is never rewritten, so it works in every permission mode. Up to 80 lines / 8,000 chars is shown unchanged; longer output is folded to the first 25 lines, the last 40, up to 40 error/warning lines from the middle and the full log path (`~/.claude/handoffs/logs/`, kept 3 days). Colour codes are stripped, progress bars keep their last redraw, repeated lines collapse. Untouched: background runs, already bounded commands (`| head|tail|wc`, redirects) and exact readers (`cat head sed jq`…). `HANDOFF_COMPACT=off` disables it, `HANDOFF_RAW=1` skips one command; read a folded log with offset/limit or grep. Savings: `python3 scripts/compact.py --stats`.

Writing the note:
1. It is a brief for whoever continues, not a retrospective: **≤ ~40 lines**, facts, changes with commit hashes, verification state and the next action; point to paths/lines instead of pasting. Location: `handoff.md` in the task folder, else `~/.claude/handoffs/YYYY-MM-DD-<slug>.md`.
2. **Never overwrite or delete an existing note** — append `## Addendum — HH:MM`; record changed facts as "Correction:". Same for CLAUDE.md, specs and memory: add or correct only; delete or rewrite only after the user confirms.
3. Include uncommitted changes and running processes (dev servers, emulators, ports).
4. Metrics: `python3 scripts/session_tokens.py <session id> --json` as the last line (subagent usage summed).
5. Check before continuing (the helper can): preservation (line count did not drop, first line unchanged) · format (all 7 headings, empty ones say "none") · facts (commit hashes exist, paths exist, push state matches `git status -sb`) · unverified items marked · conflicts with this skill listed as `file:line` + suggestion, applied only after the user confirms · only decisions confirmed by execution or the user proposed as durable memory/spec candidates.
6. Continue: start a fresh session with "read `<note path>` and continue" and tell the user one line: note path, check result, new session.

```
# Handoff — <title> (YYYY-MM-DD)
1. Objective: the user's request (near-verbatim) + preferences and corrections given during the session
2. Established facts: exact paths, symbols, commands, values, errors. Mark guesses "unverified"
3. Applied changes: per file/commit, what changed + verified? + pushed?
4. Verification: exact checks run and results, obstacles and workarounds
5. Dead ends: failed approaches not to repeat
6. Remaining plan: ordered subgoals, the immediate next command/edit, completion criteria
7. Environment: running servers, devices, ports, test accounts
Metrics: session_tokens.py --json output
```
For truncated output give a narrow command to retrieve it instead of the content; never invent observations. Raw history: grep `~/.claude/projects/**/*.jsonl`.

## Measure
- Target: the main session's context stays under ~300K for the whole task (`scripts/session_tokens.py`); compare session groups with `python3 -I scripts/compare_sessions.py out.json`.
- Comparing rule versions, the list of unverified hypotheses and the adoption rule (cost and rework both down at equal quality) are in `reference-full-v0.3.8.md`, "Measure".
