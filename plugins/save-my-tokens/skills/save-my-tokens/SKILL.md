---
name: save-my-tokens
description: Save session tokens and cost — the main session does the work itself, keeps tool results small, and continues one session while its context is small, and writes a structured handoff note to start a fresh one once it is large. Use on /save-my-tokens, "save my tokens", "hand this off", "start a fresh session", "compact and continue", when starting a multi-step task, or when a finished task leaves a long conversation.
---

# save-my-tokens — work directly, keep tool results small, one session while it is small, a note and a fresh one once it is large

Evidence, measurements and the full delegation rules (v0.3.8 text): `reference-full-v0.3.8.md`. Token principles and sources: `reference.md`. **Agents (lead, workers, option modes A/B) and the scope-enforcement hooks are in `agents.md`** — read it only when the user asks for agents or a lead is about to be called.
One-line basis: every call re-sends the whole session and ~80% of its growth is command output, screenshots and lookups → keep tool results small and, once the context is large, start a fresh session at a task boundary. Real-use replay (15 runs): rules ×0.84, plus a fresh session at each boundary ×0.68 of no-plugin cost, same results. Main working directly ×0.38–0.63 (Sonnet); handing to a lead ×0.42–1.52; on one small task, cost grew with every agent added (single $0.47–0.58 < option A $0.79–0.86 < option B $1.05–1.17).

## Rules
1. **Work directly.** Going up a model only applies when the main model is a smaller one: (a) the same fix failed twice → Opus lead with just the failure context, (b) the user asks → fresh session on that model, (c) ambiguous or design-heavy → propose in one line and let the user decide (no automatic switch). Never `/model`-switch mid-session (cache breaks). Keep tool results small (narrow reads, big output to a file).
2. **Subagents only with a reason.** A lead call without a `리드 사유:` line is denied by a hook (`scripts/lead-gate.sh`). Rules for leads, workers, option modes and scope hooks are in `agents.md`.
3. **Answer concisely**: conclusion and key points; tables/background only on request.
4. **One task = one title.** A request outside it becomes a new task folder (and a new session if the conversation is long).
5. **Connectors off by default.** Turn one on with `set_session_connector_enabled` when a request needs it, use it from the main, turn it off after.
6. **Run light.**
   - Fast mode off, effort medium (raise only for hard design/debugging, then back). Do not pass `effort` to subagents. Change only at a task boundary.
   - `scripts/context-size-guard.sh` (UserPromptSubmit, warn only): notice at 150K tokens, again every +50K. On the notice finish the task; at its boundary end the reply with a compaction suggestion and one copy-ready line in a code block, `/compact <what must survive>` — only pending results/remaining work, decisions to keep and open questions, comma-separated (e.g. `/compact 리랭커 입력 키우기 시험 결과 대기, Apple 단독 비공개, Kanana 미정 유지`); no finished work or narration. **If the last compaction left the session at 100K+ (`CONTEXT_GUARD_FLOOR`, default two thirds of the limit), the notice says so: do not suggest `/compact`, write the note and suggest a fresh session.** Seen in one real session: 23 compactions in two days, each back to ~150K, 97% of its requests above 150K. Never compact or switch mid-task; idle >1 hour → note and fresh session instead. `CONTEXT_GUARD=off` silences it.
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
- **Continue while the context is small; hand off at a boundary once it is large.** At a task boundary (work committed, or the user moves on) with the context under ~150K tokens (the `context-size-guard` notice), keep working in the same session: cache reads are cheap there and a fresh session pays to rebuild its prefix. At a boundary with 150K+, write the note and start fresh. Evidence: Web-Bench, 61 sequential tasks in 3 projects (Sonnet 5.5, 1 run, contexts peaked at 106K): one continued session $0.104 per solved task, a fresh session per task $0.190, this rule with the tool diet $0.089 (61/61 solved). Replay of a real 30-request session (large contexts): no plugin $19.85, plugin in one session $17.12 (×0.84), plugin + fresh session per boundary $13.85 (×0.68). Switch point, 189 requests in 3 long chains (Sonnet 5.5, diet on, 1 run, vs. continuing to 253K): fresh session at 150K −17% cost, same passes; 100K −27% but fewer passes (118 vs 130, not settled); 50K +48% (one bad note). `/compact` at 150K saved as much as a fresh session.
- **Idle >1 hour → fresh session.** The cache has expired and continuing rewrites the whole context at the 1h write price (~40× a cache read; 100K ≈ $0.80 on Opus vs $0.02). `/compact` also reads the context once. Keep the note current before stepping away. `scripts/idle-cache-guard.sh` (UserPromptSubmit) blocks the first prompt once after 60 min idle with 100K+ tokens (resend to pass; skipped while a background task runs or while `~/.claude/idle-guard-hold/<session_id>` (or `all`) holds a future epoch). `scripts/session_cache_state.py <transcript>` prints idle seconds, context tokens and last reply time.
- Do not change model, tools, MCP connectors, settings or CLAUDE.md mid-session (cache prefix breaks). Tool results are re-read every later turn: shrinking them comes first, short answers second.
- **Output folding (built in).** A PostToolUse hook on Bash (`scripts/compact.py --post`) changes only what Claude reads via `updatedToolOutput`; the command is never rewritten, so it works in every permission mode. Up to 80 lines / 8,000 chars is shown unchanged; longer output is folded to the first 25 lines, the last 40 (fewer if they are long), up to 40 error/warning lines from the middle and the full log path (`~/.claude/handoffs/logs/`, kept 3 days). Colour codes are stripped, progress bars keep their last redraw, repeated lines collapse. Untouched: background runs, already bounded commands (`| head|tail|wc`, redirects) and exact readers (`cat head sed jq`…). `HANDOFF_COMPACT=off` disables it, `HANDOFF_RAW=1` skips one command; read a folded log with offset/limit or grep. Savings: `python3 scripts/compact.py --stats`.

Writing the note:
1. It is a brief for whoever continues, not a retrospective: **≤ ~40 lines**, facts, changes with commit hashes, verification state and the next action; point to paths/lines instead of pasting. Location: `handoff.md` in the task folder, else `~/.claude/handoffs/YYYY-MM-DD-<slug>.md`.
2. **Never overwrite or delete an existing note.** Changes within the same session go under `## Addendum — HH:MM`, changed facts as "Correction:". **Each later handoff gets its own new file** (`handoff-2.md`, `handoff-3.md`, …): only what is still true and still needed, ≤ ~40 lines again, with the previous note's path on one line; the next session reads only the newest. Measured: one note that kept growing reached 62 kB after 20 handoffs, and every fresh session started at 36K instead of 11K tokens. Same for CLAUDE.md, specs and memory: add or correct only; delete or rewrite only after the user confirms.
3. Include uncommitted changes and running processes (dev servers, emulators, ports).
4. Metrics: `python3 scripts/session_tokens.py <session id> --json` as the last line (subagent usage summed).
   Facts the next session would look up again (confirmed only) also go to `scripts/repo-facts.py add` — see "Repo facts" below.
5. Check before continuing (the helper can): preservation (line count did not drop, first line unchanged) · format (all 7 headings, empty ones say "none") · facts (commit hashes exist, paths exist, push state matches `git status -sb`) · unverified items marked · conflicts with this skill listed as `file:line` + suggestion, applied only after the user confirms · only decisions confirmed by execution or the user proposed as durable memory/spec candidates.
6. Continue: start a fresh session with "read `<note path>` and continue" and tell the user one line: note path, check result, new session.

```
# Handoff — <title> (YYYY-MM-DD)
1. Objective: the user's request (near-verbatim) + preferences and corrections the user meant to last. An instruction given for one request is not a rule: leave it out once that request is done, or write "only for <request>"
2. Established facts: exact paths, symbols, commands, values, errors. Mark guesses "unverified"
3. Applied changes: per file/commit, what changed + verified? + pushed?
4. Verification: exact checks run and results, obstacles and workarounds
5. Dead ends: failed approaches not to repeat
6. Remaining plan: ordered subgoals, the immediate next command/edit, completion criteria
7. Environment: running servers, devices, ports, test accounts
Metrics: session_tokens.py --json output
```
For truncated output give a narrow command to retrieve it instead of the content; never invent observations. Raw history: grep `~/.claude/projects/**/*.jsonl`.

## Repo facts, loop guard, tool diet and difficulty switch (built in; no model calls)
- **Repo facts** (`scripts/repo-facts.py`, SessionStart): a fresh session gets this repository's confirmed facts, so it does not rediscover them. **A fact is confirmed only once 3 different sessions found it** (`REPO_FACTS_CONFIRM`; same `backticked` key or same text) — `add` keeps it as a candidate until then, so one task's guess never rides along in every later session; `rule:` lines (the user's own rules) count at once. The PostToolUse/PostToolUseFailure Bash hook (`--tool`) also learns, with no model call, what repeatedly is not there (a command not found, a missing Python module) and **drops a confirmed fact a later command contradicts** (an `avoid:` command that now runs, a `cmd:` command not found). File `~/.claude/handoffs/facts/<repo>.md` (outside the repo; worktrees share their main repo's file), at most 30 lines / 2,000 chars injected, newest first.
  - **Write them at a task boundary, with the handoff note:** `python3 -I scripts/repo-facts.py add "<fact>"` for each fact that execution or the user confirmed and the next session would otherwise look up again — the build/test command that works, an environment quirk, a dead end, a convention the user set. One line each, with the path or command. Not task progress (that is the note), not guesses. Never a secret value: `add` refuses token/key/password-looking text (and such lines are never injected) — write where it comes from instead (`gh auth token`).
  - **Only four kinds are accepted** (`add` refuses anything else): `cmd:` a command that works, `env:` an environment quirk, `avoid:` a dead end, `rule:` a convention the user set. What a task changed or fixed is task progress — it goes in the handoff note, never here: on SWE-Bench (sympy, 43 tasks) unrestricted facts filled with per-task fixes and grew every later turn by up to 1.5K tokens (it cost more than no plugin). `REPO_FACTS_KINDS` changes the list.
  - Wrong fact → add `Correction: …`; delete lines only with the user's OK. `show` prints them; `REPO_FACTS=off` stops the injection.
- **Loop guard** (`scripts/loop-guard.py`, PostToolUse/PostToolUseFailure on Bash): when the same command (numbers and paths normalised) fails with the same first error line 3 times in a row, it adds one note telling Claude to change approach — then Rule 1(a) applies. No judge model, output untouched, one note per failure signature. `LOOP_GUARD_N` sets the count, `LOOP_GUARD=off` disables it.
- **Tool diet** (`scripts/tool-diet.py`, SessionEnd + SessionStart; **on by default**, `off` turns it off): start without the optional built-in tools, know only their names, give one back when it is needed. Every loaded tool definition is re-sent on every request, so when a session ends, the optional tools (Skill, WebSearch, Workflow, Cron*, worktree, Monitor, NotebookEdit, …) that the repository's last `TOOL_DIET_SESSIONS` sessions (default 2) did not use are denied through bare-name `permissions.deny` rules in `<repo>/.claude/settings.local.json` (kept out of git via `.git/info/exclude`). A session's list is fixed at launch: the first session in a new folder has every tool, `seed <folder>` skips that. Agent is never cut: denied at launch it cannot come back in that session. Core tools and ToolSearch are never cut. With Skill cut, the session-start note names the installed user, repository and plugin skills and points to a file with their descriptions and paths: when a request matches a name, read that skill file and follow it; otherwise leave the list closed.
  - **Missing a tool? Give it back, do not work around it:** the session-start note lists what was left out; run the `restore <Tool>` command it gives without asking, tell the user, and call it in the next step — it works in the same session and is never cut there again. Tested (Sonnet 5.5, Claude Code 2.1.358): asked for a web search, Claude restored WebSearch by itself and used it, prompt cache intact.
  - `on` / `off` / `show`; `TOOL_DIET=off` in the environment also stops it. Measured with it on (Sonnet 5.5, vs. no plugin): −29% on 60 one-prompt SWE-Bench sessions, −19% on the 47 Web-Bench tasks both always solved; v0.5.5 again: tokens −39% / −32%, cost −27% / −13% (short / long). With the diet off neither suite showed a saving.
- **Difficulty switch** (`scripts/difficulty.py`, **off by default**, not registered): switches a session to verify-fully mode once it turns hard (≥20 calls, ≥3 different failures, ≥3 files, ≥4 edits to one file). Measured without effect: it fired in 1 of 60 SWE-Bench tasks and 2 of 55 Web-Bench sessions, only on tasks every arm solved, at +23–34% cost; the tasks that failed never tripped it. Kept for experiments (`DIFFICULTY=on` + register the hook).
- **Not taken from TokenEconomizer:** its Haiku/agent-model judge and fact-proposer calls (extra cost on every session). Installing TokenEconomizer itself on top is still possible; turn its micro-skills and loop guard off then, or the two inject twice.

## Star and contributions
- After the first finished answer a Stop hook has you ask for a GitHub star with two buttons (Claude Code, once per computer). A hook gives the star when the user presses the star button; if they say yes in words instead, run `scripts/star.py yes`. Never bring it up again.
- The user wants to change this plugin, or a fault in it turned up: follow `contribute.md`, from the fork to the pull request.

## Measure
- Target: the main session's context stays under ~300K for the whole task (`scripts/session_tokens.py`); compare session groups with `python3 -I scripts/compare_sessions.py out.json`.
- Comparing rule versions, the list of unverified hypotheses and the adoption rule (cost and rework both down at equal quality) are in `reference-full-v0.3.8.md`, "Measure".
