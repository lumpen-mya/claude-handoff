# save-my-tokens — agent appendix (lead, workers, option modes, scope hooks)

Read only when the user asks for agents or a lead is about to be called. Core rules and the handoff note: `SKILL.md`. No Agent tool in this session? The tool diet left it out: nothing here works until `tool-diet.py restore Agent` (or `agent on` for good) and the conversation is opened again (`claude --continue`) or a new session starts. Tell the user so.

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

## Agent rules
1. **A lead only with a reason.** Put `리드 사유: parallel (user approved) | long job 30min+ | user request | Opus after main failed` in the prompt; `scripts/lead-gate.sh` (PreToolUse hook) denies lead calls without it. Pass the user's request near-verbatim + the task folder. The main never writes briefs, splits work or picks worker tiers; the lead records its delegation decision in `delegation.md` (D4).
   - **Parallel leads (optional, unverified):** never automatic. The main proposes it, noting 2–3× cost and no time saved (n=1), and uses it only after approval. Only for already-separate scopes (different sub-repos / disjoint files), one task folder per lead with `Scope:` in `request.md`, same-repo leads in separate worktrees (2+ branches → reviewer before merging). Shared files (stores, i18n, shared types, routing, package.json, lock files) stay out of parallel work. Max 3 leads; workers + helpers ≤4 across all leads; emulator/Metro one lead at a time.
2. **Pass paths, not content.** Relay a lead's or worker's report as result path + 3 lines at most; never re-summarise. A repeated completion notice gets no answer.
3. **No polling.** After starting an agent do not repeatedly query its status (the app sends completion notices). Headless: wait once (≤5 min), report one line.
4. Subagents cannot start subagents: when a lead delegates, the main starts each worker in the briefs' order and relays lead↔worker messages with SendMessage. It does not read briefs, sources or logs itself.

## Enforcement hooks (`agent_type`/`agent_id` verified present in PreToolUse and SubagentStop input, 2026-12-04)
- `scripts/scope-guard.py` (PreToolUse): restricts subagents only when `~/.claude/handoffs/scope/<agent_type>.json` exists (main session and agents without a policy pass). Keys: `root`, `read` (allowed paths with optional `from`/`to` line range; Read must pass offset+limit inside it), `deny_read` (globs), `write` (allowed globs), `bash:"deny"`, `max_denials` (default 2 — after that the reason becomes "stop and report it under Blocked"). Denials are counted in `scope/.state/<agent_id>.n`. `SCOPE_GUARD_DIR` overrides the folder.
- `scripts/format-guard.py` (SubagentStop): `scope/format.json` maps `{"<agent_type>":"json|diff"}`; a wrong final message is sent back at most 2 times. Off unless the file exists.
- Agent definitions carry `maxTurns`: runner 15, helper 25, reviewer 30, worker-haiku 20, worker and worker-opus 40 (lead none).
- Policies are per task: clear them at the end with `python3 scripts/scope-clear.py` (keeps `format.json`). Same-type workers in parallel would share a policy — run them one after another.

## Option modes (default is the single-model main in `SKILL.md`; only on the user's request; both unmeasured at scale)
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
