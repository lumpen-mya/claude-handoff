---
name: save-my-tokens
description: Save session tokens and cost — the main session does the work itself, keeps tool results small, and writes a structured handoff note at every task boundary to start a fresh session. Use on /save-my-tokens, "save my tokens", "hand this off", "start a fresh session", "compact and continue", when starting a multi-step task, or when a finished task leaves a long conversation.
---

# save-my-tokens — work directly, keep tool results small, a note and a fresh session at every boundary

Evidence, measurements and the full delegation rules (v0.3.8 text): `reference-full-v0.3.8.md`. Token principles and sources: `reference.md`. **Agents (lead, workers, option modes A/B) and the scope-enforcement hooks are in `agents.md`** — read it only when the user asks for agents or a lead is about to be called.
One-line basis: every call re-sends the whole session and ~80% of its growth is command output, screenshots and lookups → keep tool results small and start a fresh session at task boundaries. Real-use replay (15 runs): rules ×0.84, plus a fresh session at each boundary ×0.68 of no-plugin cost, same results. Main working directly ×0.38–0.63 (Sonnet); handing to a lead ×0.6–1.5; on one small task, cost grew with every agent added (single $0.47–0.58 < option A $0.79–0.86 < option B $1.05–1.17).

## Rules
1. **Work directly.** Going up a model only applies when the main model is a smaller one: (a) the same fix failed twice → Opus lead with just the failure context, (b) the user asks → fresh session on that model, (c) ambiguous or design-heavy → propose in one line and let the user decide (no automatic switch). Never `/model`-switch mid-session (cache breaks). Keep tool results small (narrow reads, big output to a file).
2. **Subagents only with a reason.** A lead call without a `리드 사유:` line is denied by a hook (`scripts/lead-gate.sh`). Rules for leads, workers, option modes and scope hooks are in `agents.md`.
3. **Answer concisely**: conclusion and key points; tables/background only on request.
4. **One task = one title.** A request outside it becomes a new task folder (and a new session if the conversation is long).
5. **Connectors off by default.** Turn one on with `set_session_connector_enabled` when a request needs it, use it from the main, turn it off after.
6. **Run light.**
   - Fast mode off, effort medium (raise only for hard design/debugging, then back). Do not pass `effort` to subagents. Change only at a task boundary.
   - `scripts/context-size-guard.sh` (UserPromptSubmit, warn only): notice at 150K tokens, again every +50K. On the notice finish the task, and at its boundary write the note and move to a fresh session. Never compact or switch mid-task. `CONTEXT_GUARD=off` silences it.
   - At the start of a task, if the tool/skill list is long, name what the task won't need and suggest turning it off next session. Never change them mid-session.
   - Keep global `CLAUDE.md` short; long procedures and history go to the skill or reference. Propose trims; edit only with the user's OK.

## Where a task runs: here, a subagent, or its own session
Decide when a request arrives, and again when work you notice comes up.
- **Here:** quick things (a question, a read, one edit, a few tool calls), and the one follow-up that acts on what this session just found (the fix for what you diagnosed, a tweak to what you just built) while nothing else is in flight here — a new session would have to find it all again.
- **A subagent:** a piece of the current task whose result you need in this turn (wide search, reading many files, running checks or a review). It reports back here; it is not a session.
- **Its own session:** a task of its own — it ends in something of its own (a commit, branch or PR, a change in another repository), a short brief is enough to start it, and the user may want to open, steer or review it apart from this work. Several such tasks run in parallel only when no two touch the same files; say in each brief what it must not touch.
- **Who decides:** a task the user named → ask once, "new session or here?", and follow the answer. Work you noticed yourself → propose it, start nothing until the user says so. "Run it separately / in the background" → start it without asking.
- **Always a fresh session — no shared context.** That is the point: a clean, small context for the new task. In the desktop app start it with `context: "fresh"`, never `"fork"` (a fork copies this whole conversation and costs as much as staying here). Elsewhere (terminal `claude`, other agents), save the brief below as `handoff.md` in the task folder and tell the user in one line to start a fresh session with "read `<path>` and continue".
- **The brief carries everything.** The new session sees nothing of this conversation — only the disk, the global `CLAUDE.md`, memory and this plugin's start hook (so these general rules come along by themselves). Fill every heading; write "none" when empty; paths and commit hashes, not "as found above":
```
# Brief — <title> (YYYY-MM-DD)
1. Task: the user's request, near-verbatim
2. Where: repository path, branch, files or area; how to build, run and test it
3. Done when: the checks that must pass, what to look at with its own eyes, commit or not; push, deploy and anything outward only after asking the user
4. Decisions and constraints: what the user chose or corrected in this conversation, conventions and preferences that apply
5. Known and tried: facts with paths and commit hashes; approaches that failed (do not repeat)
6. Do not touch: files another session is editing, someone's uncommitted work, other repositories
7. Read first: memory files and notes, by path
8. Report: result first — what changed (commits), what was verified, what was not, what needs the user; the parent may see only the first few hundred characters
```
  In the desktop app's session tool: headings 1–3 and 8 go in `prompt`, 4–7 in `background`.
- **When it reports back:** its report is a claim, not proof — check the commits or files before telling the user it is done. Follow-ups go to the same session (it has the context), not a new one.
- A new, unrelated request while you are mid-task → hand the current task off (note or session), then answer it. A small correction → just adjust.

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
