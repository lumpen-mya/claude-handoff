---
name: handoff
description: Keep sessions cheap on whatever model the user picked. The main session does implementation, investigation and fixes itself (15 replays of a real session, same results); a smaller-model main session goes up to a bigger model only after the same fix fails twice, on the user's request, or for an ambiguous/design-heavy request the user agrees to; a lead subagent is used only with a stated reason (parallel, long job, user request, bigger model after failure) and then does the whole job itself, returning short summaries plus markdown paths. At every task boundary (work committed, or the user moves to another piece of work), write a structured handoff note and continue in a fresh session that reads only the note (×0.68 of no-plugin cost). Use when the user says /handoff, "hand this off", "start a fresh session", "compact and continue", "새 세션으로 넘겨", "정리하고 새로 열어", when starting a multi-step task in a project that uses this setup, or when a titled piece of work is finished and the conversation has grown long.
---

# handoff — the main session (any model) works directly, leads only with a reason, notes carry the state

## Why
- Every call re-sends the whole conversation of that session. Whatever the session reads or runs stays in it and is paid for again on every later call.
- Measured on our own sessions (49 sessions, 2026-09 to 2026-11, `scripts/compare_sessions.py`):
  - A fresh start from a handoff note begins at ~100K tokens; right after auto-compaction it is ~125K. From there **both grow by 50–80K every 50 calls** if the session does the work itself.
  - About 80% of that growth was command output, screenshots and lookups; the assistant's own text was ~4%.
  - Output tokens per call were the same everywhere (~600). Cost differences come from input.
  - Subagent first turn (2026-11-12, one session, 28 subagents, n=1 for the allowlisted agent): ~10.8K input tokens with a `tools:` allowlist vs ~55K without; two delegated jobs of 3–4 tool calls cost ~64K new input each.
- So a handoff alone is not enough: keep tool results small (narrow reads, big output to a file) and start a fresh session at task boundaries or after an idle hour.
- **Why the main session works directly (v0.3.5, 2026-11-30)**: 30 paired runs per size against Opus 5.5 solo, graded by hidden tests (implementation of 1/3/5 modules, a 7-turn session, investigation L/M/H), official prices, 1h cache. Sonnet main doing the work itself: cost ×0.38–0.63, time ×0.58–0.78, quality equal (1–7 modules all passed). Handing to a lead added a fixed setup cost every time — Sonnet lead ×0.6–0.8 and it lost a null-input edge case in the hand-off (13/30 on the hardest task, 30/30 when Sonnet did it directly); Opus lead ×1.4–1.5. On one large 7-module request (1 run each): plain Opus $0.98, Opus with these rules working directly $0.75, Sonnet direct $0.41, any lead $0.90–1.39. Details: `docs/experiments/2026-11-30-sonnet-direct.md` in the repo. **Real-use replay** (one real 30-request session replayed in one conversation, Opus main both ways): Opus without these rules $18.62 / 33 min, Opus with them $14.72 / 29 min (×0.79), same commits and passing tests (first replay; over 15 replays ×0.84 in one session, ×0.68 with a fresh session at each boundary). So the rules help on any model; the model is the user's choice.
- History — why one lead working alone was the default in v0.3.3: on one 12-module task (T5, 332 hidden tests, estimated prices, 3 runs each) Sonnet main + Opus lead alone (D) scored 332×3 at $11.7 average; the delegated structure with worker tiers (C6) scored 332×3 at $12.6; Opus solo (A) $13.7; the earlier v0.3.2 structure (Sonnet main / Fable lead / Opus workers, B) $19.1. Splitting never clearly beat working alone at this size; coordination was the main extra cost. One task only — do not generalise far.
- Paper basis for the note format (the boundary rule for compacting is our reading of the paper's Nominal-cost columns, not stated in the paper): Belcak et al., "You don't need long context" (NVIDIA, arXiv 2611.05306). Sources and details: `reference.md` (read only when needed).

## Roles and models
| Role | Who | Model | Does |
|---|---|---|---|
| Main | the session the user talks to | whatever the user picked (not pinned) | Talks and does the work itself — implementation, investigation, fixes of any size (rule 1). A smaller-model main session goes up to a bigger model only after two failed fixes, on request, or for an ambiguous/design-heavy request the user agrees to |
| Lead | `handoff-lead` | same as the main session (`model: inherit`); a bigger model (e.g. Opus) after a smaller-model main session failed; Fable (optional) only for special work | Only with a stated reason (`리드 사유:` — parallel work the user approved, a long job, the user's request, Opus after failure; enforced by `scripts/lead-gate.sh`). Then does the whole job alone by default; splits into worker briefs only when the delegation conditions hold |
| Worker, Opus tier | `handoff-worker-opus` | large tier (`opus`) | Delegated modules with many empty, boundary or undo branches |
| Worker, Sonnet tier | `handoff-worker` | mid tier (`sonnet`) | Delegated ordinary modules |
| Worker, Haiku tier | `handoff-worker-haiku` | small tier (`haiku`) | Delegated trivial modules (one- or two-line edits) |
| Reviewer | `handoff-reviewer` | large tier (`opus`) | Only before a high-risk merge or push: re-checks commits, diffs and the verify log. No code edits |
| Helper | `handoff-helper` | small tier (`haiku`) | Chores that need a little thought — summarising/comparing results, checking screenshots, wording swaps inside the range a brief names, simple tidy-ups, finding cause candidates in logs, merging non-overlapping branches. No other edits |
| Runner | `handoff-runner` | small tier (`haiku`) | Fixed commands that repeat — the same verbatim command set run several times or over several targets (more than 3 tool calls in total, or long output sent to a file), checkable by numbers/output; returns the numbers. No judgment, interpretation, summaries or code edits |

**Model tiers — always the latest version of each family.** The rules speak in tiers, not versions; on another tool use the same tier:

| Tier | Claude Code | Codex (OpenAI) | Gemini CLI | Grok |
|---|---|---|---|---|
| Large — hard or branch-heavy work, review, after two failed fixes | Opus | Astra | Pro | flagship Grok |
| Mid — everyday implementation | Sonnet | Sol | Flash | lower-cost Grok |
| Small — fixed commands, chores | Haiku | Luna | Flash-Lite | lower-cost Grok |

- The agents ship with this plugin with their models set by tier alias (`opus` / `sonnet` / `haiku`), never a version number, so they always run the latest version of that tier; when the lead should run on Opus or Fable, the main session overrides its model with the Agent tool's `model` parameter (rule 2). Set the main model per project: copy `examples/settings.json` to `<project>/.claude/settings.json`.
- All agents carry a `tools:` allowlist (base Read, Bash, Glob, Grep; lead and workers: + Edit, Write; helper: + Edit; runner and reviewer: base only). No MCP or browser tools. Reason: it cut the fixed first turn of a subagent from ~55K to ~11K input tokens in our logs (n=1 sample, direction only).
- A project may define its own agents with the same roles (project rules baked in); use those instead when they exist.

## Rules for the main session
1. **The main session does the work itself, on whatever model the user picked (2026-11-30, measured).** Implementation, investigation and fixes of any size are done directly by the main session — no lead by default. Basis (30 pairs per size vs Opus solo, graded by hidden tests): Sonnet main doing it directly cost ×0.38–0.63 with shorter time and equal quality (1 to 7 modules all passed). Handing to a lead added a fixed setup cost each time: a Sonnet lead was ×0.6–0.8 and lost an edge case in the hand-off (missed a null-input case 13/30 runs), an Opus lead was ×1.4–1.5. On 15 replays of a real Opus session the rules cut cost to ×0.84 in one session and ×0.68 with a fresh session at each task boundary, same results. Tip, not a rule: a Sonnet main session cost ×0.38–0.63 of Opus solo with equal quality on spec-clear module work.
   - **When to go up to a bigger model** (only when the main session runs a smaller model such as Sonnet): (a) the same fix failed twice (tests fail, same error repeats) → an Opus lead with only the failure context; (b) the user asks for Opus → start an Opus session from the beginning; (c) before starting, the request is ambiguous or needs big design decisions → the main session proposes Opus in one line and the user decides (no automatic switch). Never switch models mid-session with `/model` — the cache breaks.
   - Keep tool results small (narrow reads, big output to a file) since the main session now carries the work.
2. **A lead only with a stated reason (D1).** Reasons: parallel work the user approved, a long job (30 min+) where the main context must be protected, the user's request, or Opus after the main session failed. Put a line `리드 사유: <reason>` in the lead prompt; `scripts/lead-gate.sh` (PreToolUse hook on Agent) denies lead calls without it. Pass "the user's request (near-verbatim) + task folder" to `handoff-lead`. The lead works alone by default and decides itself whether to delegate (D2), recording the decision in `delegation.md` (D4). The main session never writes briefs, never splits work and never picks worker tiers.
   - **Lead model**: same as the main session by default (`model: inherit`); a bigger model such as Opus after a smaller-model main session failed (Agent tool `model` parameter). **Fable** (optional): only when special work such as 3D needs it, on the user's request or as the main session's proposal. The Fable lead (v0.3.2 structure) was the most expensive at $19.1 (T5, one task). The lead still picks worker tiers itself.
   - **Parallel leads (optional, v0.3.4, hypothesis, not verified)**: not automatic. When a job looks long, the main session may propose parallel work to the user, saying it costs more, and uses it only after the user approves (or when the user asks for it). Basis: 2026-11-27 trial, difficulty L/M/H one run each (n=1) — cost 2–3x, no time saved. Even then, several leads may run at once only when the scopes are already separate — different sub-repos, or requests whose files clearly do not overlap. One task folder and one lead per scope, each folder's `request.md` stating `담당 범위:` (repo + files/dirs). Same repo is allowed only with disjoint files, and then each lead works in its own worktree and commits on its own branch; the branches are merged into the current branch afterwards (2+ branches → reviewer first). Shared files (stores, i18n, shared types, routing, package.json, lock files) must not be touched by parallel leads — a task that needs them runs alone or after the others. If scopes overlap or are unclear, run them one after another. Max 3 leads at once; the 4-agent limit for workers + helpers counts across all leads. Emulator, Metro (8083) and build caches are shared: only one lead uses them at a time. The main session still never splits one task into pieces — it only keeps separate requests apart.
   - **Runner, direct**: read-only fixed commands that repeat (as in the Runner row) may go straight to `handoff-runner` with an instruction of 3 lines or less (no brief, no file edits).
   - (v0.3.2's single-track route — the main session writing a one-page brief straight to a worker — is removed in v0.3.3: D1 sends all non-direct work to the lead, and that route's cost effect was never measured.)
3. **Pass paths, not content (C7).** Read only the lead's result path and its 3 lines. Relay a lead's or worker's report to the user as the path + 3 lines at most — never re-paste or re-summarise the note. If the same completion notice arrives again (same agent, same result path, nothing new), do not answer it.
4. **Wait without polling (C1).** 대기: 에이전트를 띄운 뒤 상태를 반복 조회(ListAgents, ls 반복)하지 않는다. 한 번 기다리고(sleep 300 같은 명령 1회, 최대 5분) 끝났는지 한 번 확인, 아니면 다시 같은 방식으로 기다린다. 5분마다 한 줄로만 보고한다. (In the app, background completion notices make waiting unnecessary; this matters most in headless runs.)
5. **Answer concisely.** Conclusion and key points only. Tables and background only when the user asks. Never re-paste what was already shown.
6. **One task = one title.** Name the task in one line. A request outside it becomes a new task folder (and, when the conversation is long, a new session).
7. Subagents cannot start subagents: when the lead delegates, the main session starts each worker named in the lead's briefs, in the briefs' order (C2 "언제"), and carries messages between the lead and the workers by SendMessage (worker questions under C6, the lead's answers and re-briefs under C14/C16). It does not read briefs, interfaces, sources or logs itself.
8. **Connectors are off by default (토큰 절감).** claude.ai connectors (Notion, Slack, Docs, Data, Meetings, …) stay off. When a request needs one, the session turns it on with `set_session_connector_enabled` (tools are usable from the next turn), uses it, and turns it off again when the job — or the repeated job — is done. The main session does connector work itself (subagents do not inherit this). Non-connector servers (dec, easel, scheduled-tasks) are not covered.
9. **Run light by default (v0.3.8).**
   - **Fast mode off, effort medium.** Fast mode stays off unless the user asks for it or says it is urgent (it burns credits). Reasoning effort defaults to medium; raise it only for hard design or debugging and set it back afterwards. Do not pass `effort` to subagents unless told to. Change these at a task boundary, never mid-session (the cache breaks).
   - **Hand off by context size, not only by boundary.** `scripts/context-size-guard.sh` (UserPromptSubmit hook, registered by the plugin) only warns, never blocks: once the context passes 150K tokens (`CONTEXT_GUARD_TOKENS`) it shows a one-line notice, again for every further 50K (`CONTEXT_GUARD_STEP`); `CONTEXT_GUARD=off` silences it. On the notice, finish the current task, and at its boundary (right after the commit, or when the user's next request is a new task) write the note and move to a fresh session instead of letting auto-compaction run. Mid-task, never compact or switch.
   - **Tool and skill diet.** At the start of a task, if the tool/skill listing is long, name the ones the task will not need (duplicate browsers, unused MCP servers, rarely used skills) in one line and suggest turning them off at the next session start. Never change them mid-session. Connectors stay off by default (rule 8).
   - **Short standing instructions.** Global `CLAUDE.md` (and `AGENTS.md`) hold only rules that apply to every session, kept short; this skill and the SessionStart hook carry the details. Move long procedures, measurements and history out of `CLAUDE.md` into the skill or a reference file. Propose the trim; edit only with the user's OK (add or correct only otherwise).

## Workflow
1. **Open a task folder**: `~/.claude/handoffs/tasks/YYYY-MM-DD-<slug>/`. Everything below is written there.
2. **Lead**: pass the user's request (near-verbatim) and the folder. Follow-up work in the same project goes to the same lead by SendMessage while it is available.
3. **Lead works alone (default, D1)**: implements, tests, commits, writes `result-<N>-<slug>.md` and returns the path + 3 lines. Rules it follows while working: batched commands (C8), narrow reading, big output to a file (C8–C12), short output (D5).
4. **Lead delegates (only when D2 holds)**: it writes `delegation.md`, `plan.md`, one interface per module (C3) and one six-item brief per bundle (C2, with a spec checklist C13 and a worker tier C18), then returns the brief paths in order. The main session starts each worker at its tier; each returns its result path + 3 lines. The lead checks each result's checklist table and runs that module's tests before the next bundle (C14, C16); missing items go back to the same worker. Workers + helpers: 4 at most.
5. **Questions**: ask the user what the lead could not resolve. Do not let agents guess.
6. **Report as each finishes**: tell the user what landed and what is unverified as soon as an agent returns. Once per completion, as the path + 3 lines; a repeated notice gets no answer.
7. **Verify once**: when the lead worked alone, its own test run is the check. When it delegated, the full build and test suite run once after all bundles report done; failures go to the lead, which sends each to the owning worker.
8. **Reviewer** (only before a high-risk merge or push — merging 2 or more branches, pushing or deploying to a shared or production branch, or changes to security, permissions, payments or data migrations): pass the result paths and the verify log. It writes `review.md` and returns pass or the list of problems. Problems go back to the lead.
9. **Close the task**: write the handoff note (below) into the folder as `handoff.md`. The next task starts from that note only.

Things the user must see (screenshots, a rendered page) are saved in the task folder by the subagent; the main session only gives the path.

## Delegation rules (lead → workers)
The full rule text (D2–D4, C2, C3, C5, C6, C8–C18) lives in `agents/handoff-lead.md` and, for the worker side, in the three worker agents. Summary:
- **When**: D2 — at least two of: 3 or more independent tracks, each large / the lead's context likely to pass ~300K tokens / the lead alone would take over ~30 minutes (delegation saves time, costs ~8% more; measured 2026-11-26). Only one → no delegation. If the user asks for speed/parallel work and there are 2+ tracks, delegate directly.
- **Record**: D4 — one line in `delegation.md`: delegated or not, why, the context size at that moment.
- **Brief** (C2, 2,500 characters or less): 누가 (worker name) / 무엇을 (module and done criteria) / 언제 (order 1→2→3, one after another) / 어디서 (files to edit, interface paths to read) / 왜 (its role in the whole) / 어떻게 (method and verify command), plus the spec checklist copied sentence by sentence (C13), with empty and boundary inputs in it (C15). The exact brief path goes in the message (C17).
- **Interface** (C3, 800 characters or less): only the external contract — names, input/output types, up to three failure conditions, and side effects (what a call writes or changes).
- **Worker tier** (C18, generalised; fixed by the lead before the briefs): many empty/boundary/undo branches → `handoff-worker-opus`; ordinary → `handoff-worker` (Sonnet); trivial → `handoff-worker-haiku`. Caution: the experiment's full marks used a fixed per-module list; in the one run where the lead picked tiers from this general rule (C6T) it chose Opus for all 4 workers and cost about 27% more — the general version can cost more.
- **Worker side**: reads only its brief and the interfaces it names (C5, C10), batched commands (C8), big output to a file (C11), lists a path once (C12); asks the lead at most 6 times, one question at a time with what / why / fallback, then reports 「누락」 (C6); runs its module tests and writes a pass/fail table per checklist item, committing only when all pass (C15).
- **Lead side**: checks the table and the test file compiles (C14), re-sends only the failed items to the same worker, runs the module tests once itself before the next bundle (C16).
- **Limit**: workers + helpers together 4 or fewer (effect not verified).
- Each worker edits and stages only its own files (`git add <paths>`, never `git add -A`) and never reverts or reformats files it does not own.

## Results
`result-<N>-<slug>.md` (written by the agent) starts with this fixed block — the main session and later agents read only this block:
```
Done: (3 lines max — include commit hashes)
Next: (3 lines max — hand-offs, unverified items)
Blocked: (or "none")
```
A `## Details` section below is optional (verify numbers, the C15 checklist table for workers, out-of-scope findings, log and screenshot paths).

Large results (logs, diffs, canvases, earlier notes): never paste or read them whole — keep them in a file and read only the tail or the error lines (C11).

## Continuing and replacing an agent
- Work that continues in the same project goes to the same lead by SendMessage, so what it already read is reused. A delegated bundle's follow-up goes to the worker that owns it.
- Takeover note `takeover-<N>.md` in the task folder (written by the agent being replaced, 40 lines or less): `Done:` what was done, with commit hashes / `Next:` what to do next, starting with the immediate command or edit / `Blocked:` what is stuck, or "none" / `Pointers:` up to 10 `file:line` places worth re-opening. Ask for it at a session handoff or when an agent has failed; it is the one extra file a new agent reads besides its request or brief.
- Basis (v0.3.2 first check, small fixture, 2 runs per arm): continuing one agent by SendMessage used 0.88× the weighted input of a new agent per job, 12/12 correct. Not measured: large jobs, real apps, a replacement point.

## Escalation
- Outside its conditions or on failure, a runner or helper changes nothing, writes it under "Blocked:" and returns; the main session reruns the job one tier up (runner → helper → lead).
- A delegated worker that runs out of questions reports 「누락」; the lead fills the interface or answers and re-briefs the same bundle, and carries the missing items into the next brief (C6).

## Handoff note (at a task boundary)
Only at a boundary — compacting mid-task breaks prompt caching and can raise real cost.

Session rules (2026-11-30; cache TTL is 1 hour):
- **One task per session; hand off at every task boundary (2026-12-01, measured).** A task boundary is when a piece of work is committed or the user moves to a different piece of work. There, write the note (below) and continue the next request in a fresh session that reads only the note — do not wait for the context to grow. On a replayed real 30-request session (15 paired runs, Opus main): counting only runs that finished every request (no plugin 13/15, one session 11/15, fresh session at each boundary 15/15): no plugin $19.85, plugin in one session $17.12 (×0.84), plugin + fresh session at each boundary **$13.85 (×0.68 vs no plugin, cheaper in 13/13; ×0.78 vs one session)**. Mid-task, never compact or switch.
- **Idle over 1 hour → fresh session.** The cache has expired, so continuing re-writes the whole context at the 1h write price (about 40x a cache read; 100k tokens ≈ $0.80 on Opus vs $0.02). `/compact` also reads the whole context once, so it does not avoid this. Keep the note current before stepping away, while the cache is still warm. `scripts/idle-cache-guard.sh` (register as a UserPromptSubmit hook: `bash <this skill folder>/scripts/idle-cache-guard.sh`) blocks the first prompt once (60 min idle and 100k+ tokens; resend to pass; skipped while this session has a background task running, or while `~/.claude/idle-guard-hold/<session_id>` (or `all`) holds a future epoch — write it when scheduling detached work so the user can check back in the same session), and a status line can show context size and minutes of cache left (`scripts/session_cache_state.py <transcript>` prints idle seconds, context tokens, last reply time).
- Do not change model, tools, MCP connectors, settings or CLAUDE.md mid-session — the cache prefix breaks and everything is written again.
- Output and tool results are re-read as input on every later turn: shrinking tool results (narrow reads, big output to a file, the built-in output folding below) comes first, short answers second.
- **Output folding (v0.3.7, built in, RTK-style without a separate binary).** A PostToolUse hook on Bash (`scripts/compact.py --post`, registered by the plugin) changes only what Claude reads, through `updatedToolOutput`; the command itself is never rewritten, so it works in every permission mode and never touches permissions (measured 2026-12-01: default, acceptEdits, plan, bypassPermissions, also for a command that exited 1). Short output (up to 80 lines and 8,000 chars) is shown unchanged. Long output is folded to the first 25 lines, the last 40, every error/warning-looking line from the middle (up to 40) and the full log path (`~/.claude/handoffs/logs/`, kept 3 days). Colour codes are stripped, progress bars keep only their last redraw and repeated lines collapse.
  - Left untouched: background runs, commands already bounded (`| head`, `| tail`, `| wc`, redirect to a file) and commands that read files exactly (`cat`, `head`, `sed`, `jq`, …). `HANDOFF_COMPACT=off` turns it off, `HANDOFF_RAW=1` in one command skips that command.
  - When you need a folded part, read the log narrowly (Read with offset/limit, or grep) — do not cat the whole log back.
  - Saving so far: `python3 <this skill folder>/scripts/compact.py --stats` (like `rtk gain`). First measurement on one real project (git log --stat, ls -R, lint, verify): 30,160 → 8,653 chars (−71%).

1. Write the note in the format below. It is a brief for whoever continues, not a retrospective.
   - **Keep it small: at most about 40 lines (one screen).** Facts, changes with commit hashes, verification state and the next action only; point to paths/lines instead of pasting content; no narrative. A fresh session reads this note first, so every extra line is paid for again on every turn.
   - Location: `handoff.md` in the task folder, or `~/.claude/handoffs/YYYY-MM-DD-<slug>.md` when there is no task folder.
   - **Never overwrite or delete an existing note.** If it exists, append `## Addendum — HH:MM`. Record changed facts as "Correction:" and leave the original text.
   - Same rule for other markdown you update (CLAUDE.md, specs, memory): add or correct only; delete or rewrite only after the user confirms.
2. Include uncommitted changes and running processes (dev servers, emulators, ports).
3. Metrics: `python3 <this skill folder>/scripts/session_tokens.py <session id> --json`, pasted as the last line. Subagent usage is summed automatically.
4. Check before continuing (the helper can run these):
   - Preservation: after an append, the line count did not drop and the first line is unchanged.
   - Format: all 7 headings exist; empty ones say "none".
   - Facts: commit hashes exist (`git log --oneline -1 <hash>`), paths exist, push state matches `git status -sb`.
   - Unverified: anything not checked by execution is marked "unverified".
   - Conflicts: if an existing note, CLAUDE.md or memory contradicts this skill, do not edit it — list `file:line` with a suggested change and apply only after the user confirms.
   - Promotion: propose only decisions confirmed by execution or by the user as candidates for durable memory or the project's spec docs. Apply after confirmation.
5. Continue: start a fresh session with "read `<note path>` and continue" (desktop app: start a new session with that brief; CLI: `claude "read <note path> and continue"`). Tell the user one line: note path, check result, new session.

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
- For truncated output, give a narrow command to retrieve it instead of the content. Never invent observations.
- Point to files by path and line instead of copying content.
- If the raw history is needed, grep the session transcript (`~/.claude/projects/**/*.jsonl`).

## Measure
- Target: the main session's context stays under ~300K for the whole task. Check with `scripts/session_tokens.py`.
- Compare groups of sessions (context, weighted cost per user request, compactions) with `python3 -I scripts/compare_sessions.py out.json`.
- Hypotheses still to check: 300K main target, 3 tool calls / 6,000 characters, the D2 delegation conditions (~300K lead context), the 4-agent limit, the generalised worker tiers (C18), the 2,500-character brief and 800-character interface, the reviewer only before high-risk merges. Log what happened in the handoff note and adjust.
- **Comparing rule versions**: run the same fixed task from the same commit, each in a new worktree and new session with the same request text; 3 runs per condition where possible (one run is mostly noise). Collect with `scripts/session_tokens.py --json`: main peak context; per-model requests, input (incl. cache reads) and output; cost at model prices; hidden-test score; permission denials; status polling calls; whether and why the lead delegated (`delegation.md`); wrong results (reported ≠ re-run); rework briefs; wall time.
- Adopt a change only if weighted cost (model price × tokens) and rework both go down at equal quality.
