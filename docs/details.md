# save-my-tokens in detail

Everything behind the short [README](../README.md): all measurements, the rules, what is written to disk and every switch. In Korean: [details.ko.md](details.ko.md).

## Results

**Benchmarks**: v0.7.6 against no plugin, Claude Sonnet 5.5 (95% CI in brackets):

| | Tokens | Cost | Solved |
|---|---|---|---|
| Short: 70 SWE-Bench tasks (sympy), one prompt each, one run | 11.69M → 5.68M, **−51%** (45–58%) | $5.06 → $3.45, **−32%** (25–38%) | 55 → 55 of 70 |
| Medium: 8 Web-Bench projects × 20 requests, average of 54 sessions | 13.63M → 9.36M, **−31%** (28–35%) | $4.94 → $4.09, **−17%** (15–20%) | 133.4 → 133.6 of 160 |
| Long: the jinja library (Commit0) from empty functions, 25 requests in one conversation, one run | 22.55M → 15.31M, **−32%** | $6.59 → $5.82, **−12%** | 851 → 851 of 851 tests |

- **Where it comes from.** On short and medium work mostly from leaving out unused tools, which works in Claude Code only. In longer sessions those tokens are mostly cache reads, the cheapest kind, so the cost falls less than the tokens: in the medium suite the tools alone saved 22% of the tokens but no clear part of the cost. The rest is the short-output rule, new in v0.7.6. On the long project nearly all of the saving is cache reads: the conversation compacted twice at about 169K tokens instead of once at 371K.
- **The short row was measured without that rule.** On short tasks it made no clear difference (cost −4%, −11% to +3%).
- **The medium row is an average.** The first run of each project gave −34% tokens, −20% cost and 131 → 125 solved. The five projects that had lost tasks were run again, 17 pairs side by side and 4 more sessions with the plugin (25 sessions without it, 29 with it). In the 17 pairs 267 → 264 of 340 were solved, no clear difference; a loss of up to 4 points cannot be ruled out. The sessions of a project are averaged first, then the 8 projects are added up.
- **The long row is one pair,** so it has no interval, and both sides passed every test, so it cannot show a small loss. Medium and long runs in full: [record](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2027-01-01-medium-long.md).
- **If you use subagents,** Agent stays in and the saving is smaller. Without the short-output rule: −35% tokens and −20% cost on the short tasks, −16% tokens and no clear cost difference on the medium ones.
- In the short work and the first medium run, the runs with the plugin were made a few hours after the runs without it. The later pairs and the long work ran side by side.

**Very long conversations**: the short and medium work above never grows past 90K tokens. In 3 conversations of 120 to 140 requests, run twice, compacting at about 167K tokens instead of Claude Code's default of about 365K cut the cost by **33%** (22–42%) after the first 130K tokens, and by 24% over the whole conversation. Solved: 304 → 299 of 399, no clear difference. The first run solved 10 fewer, 9 of them in one project, so everything was run again; the second solved 5 more. All numbers: [v0.7.6 runs](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-31-v0.7.6.md).

**Real work** — one real 30-request session replayed 15 times, same start commit, Opus main in all arms (measured with v0.3.5, which started a fresh session at every task boundary; since v0.5.0 a session continues below ~150K tokens, and this replay has not been repeated):

| | All work done | Cost (completed runs) | Time |
|---|---|---|---|
| No plugin | 13/15 | $19.85 | 35 min |
| **With the plugin** | **15/15** | **$13.85 — ×0.68 (95% CI 0.59–0.78), cheaper in 13/13** | 34 min |

Runs that skipped a request (they asked a scoping question instead of implementing one cross-repo change) are excluded from the cost comparison. All runs passed typecheck and tests.

**Controlled** — 7 task sizes, 30 paired runs each (Opus lead: 10 each, 30 on the hardest implementation), vs Opus 5.5 solo, hidden-test graded:

| Who does the work | Cost vs Opus solo | Quality |
|---|---|---|
| Sonnet main, directly | ×0.38–0.63 | equal |
| Sonnet main → Sonnet lead | ×0.42–0.78 | lost an edge case (17/30 on the hardest) |
| Sonnet main → Opus lead | ×1.38 and ×1.52 on the two larger implementation sizes, ×0.45–0.68 on the other five | equal |

The replay and the controlled runs were made in Claude Code on front-end work only. The v0.5.4 benchmarks below also cover a Python library (sympy) and an Express server.

## Rules
1. The main session does the work itself, on your model. A smaller model goes up to a bigger one only after the same fix fails twice or on request.
2. A subagent lead only with a reason (`리드 사유:` — parallel, long job, user request, bigger model after failure); enforced by a hook.
3. At a task boundary (committed, or moving to another task): continue in the same session while the context is under ~150K tokens; above it, write the handoff note and start a fresh session. If you just go on, the conversation compacts by itself at about 167K (about 250K if the last compaction still left 110K or more).
4. Idle over an hour → fresh session (the cache has expired); a hook stops your first message once; send it again and it runs.
5. Keep tool results small: read ranges, send long output to a file, and the plugin's built-in Bash hook folds long output to head, tail and error lines with the full log path (RTK-style, no extra binary; every permission mode, measured −71% on one project).
6. Decide where each task runs: here (quick things, the follow-up to what you just found), a subagent (a piece you need back now), or its own session (a self-contained task; parallel only when files do not overlap). A new session is always fresh — no shared context — and gets a brief in a fixed 8-part form (task, where, done when, decisions, known and tried, do not touch, read first, report result first). You choose for the tasks you name; nothing Claude proposes starts without your OK.

Codex: the plugin installs there too, with output folding and the context, idle and repeated-failure notices; agents and the automatic tool diet are Claude Code only. What it saves with GPT there is not measured yet — see [codex/](https://github.com/lumpen-mya/claude-handoff/blob/main/codex/README.md).

Grok Build in the terminal (`grok`): the same, installed with `grok plugin install`, or taken over from Claude Code without a step of its own — see [grok/](https://github.com/lumpen-mya/claude-handoff/blob/main/grok/README.md).

Antigravity (`agy`, Gemini models): the same, installed with `agy plugin install`. Four small tasks, twice each: −63% input tokens, −20% without the largest task — see [antigravity/](https://github.com/lumpen-mya/claude-handoff/blob/main/antigravity/README.md).

Grok Build app (formerly Cursor) and `cursor-agent`: output folding, the short rules and the skill; copy the plugin folder to `~/.cursor/plugins/local/`. Four small tasks with GPT-6.2 Sol in `cursor-agent`: about −11% estimated cost, +5% on the shortest one; not measured on real projects — see [cursor/](https://github.com/lumpen-mya/claude-handoff/blob/main/cursor/README.md).

## What it records and changes on your machine (v0.7.8)
Everything is local: no hook makes a network or model call, except the star you approve yourself (below). The parts that write files or settings are below. `<skill>` stands for `~/.claude/plugins/cache/claude-handoff/save-my-tokens/<version>/skills/save-my-tokens`; you can also just ask Claude, for example "turn the tool diet off".
- **Tool diet — on by default (v0.6.1).** Definitions of unused built-in tools are re-sent with every request, so sessions start without the optional ones (Skill, WebSearch, Workflow, Cron…, Monitor, worktree tools, …) and Claude keeps only their names. When one is needed, Claude gives it back itself, in the same session, without asking; it then stays in that repository, as does any tool used in the last 2 sessions. **Subagents (Agent) are left out the same way since v0.7.6, with one difference:** Agent cannot come back while the session runs. Ask for subagents, and Claude gives it back and tells you to open the conversation again (`claude --continue`) or to start a new one. Opening it again keeps the conversation, but writes its cache once more. How: when a session ends, the names go to `permissions.deny` in `<repo>/.claude/settings.local.json`, and that file to `.git/info/exclude`. A session's tool list is fixed at launch, so the first session in a new folder still has every tool; `python3 -I <skill>/scripts/tool-diet.py seed <folder …>` skips that wait. To always keep Agent: `python3 -I <skill>/scripts/tool-diet.py agent on` (about 3K more tokens per request; two measurements: 2.8K and 3.5K), or tell Claude "always keep Agent"; `agent off` always leaves it out, `agent auto` is the default. All three count from the next session. Outside git it uses the nearest folder with a `.claude` directory; your home folder never is. It only ever denies tools, never allows any, and leaves your own rules alone. **Turn it off with `python3 -I <skill>/scripts/tool-diet.py off`;** each repository gets its tools back when its next session ends, or at once with `restore`.
  - With Skill left out, Claude still finds your own and plugin skills: it gets their names, and their descriptions stay in a file it opens only when a request matches. Skills bundled with Claude Code or claude.ai are not in that file: type `/name`, or restore Skill.
  - **Claude desktop app (v0.7.7):** the app loads tools of its own into every session. The browser pane, iOS simulator, artifact and visualize tools are left out in the same way when the last 2 sessions did not use them, and Claude gives them back when a request needs them. To always keep one: `tool-diet.py keep mcp__Claude_Browser` (or `mcp__Claude_Code_iOS_Simulator`, `mcp__claude-artifacts`, `mcp__visualize`). This counts from the next new conversation; one that is reopened keeps its size.
  - Also `python3 -I <skill>/scripts/tool-diet.py show` · `restore [Tool …]` · `keep <Tool …>` (inside the repository)
- **Earlier compaction — on (v0.7.6).** With a large context window Claude Code compacts by itself only at about 365K tokens, and until then every request reads all of that again. The first session with the plugin sets `autoCompactWindow` to 200,000 in your Claude Code settings (`~/.claude/settings.json`), so it compacts at about 167K, after the notice at 150K. It does this once, for all your projects, and not if you have chosen anything about compaction yourself; `/autocompact` still changes it. The plugin also tells Claude Code what the summary must keep, as in its handoff note: your requests and lasting instructions, decisions, paths and commands, what was checked, what is still running, failed attempts and the next step; what you write after `/compact` comes first. Measured: 33% less cost in very long conversations, about as many tasks solved ([Results](#results)). Compacting still drops detail, and those conversations were rows of small projects; for one long task that needs every earlier step you may want it later. Since v0.7.7 a conversation that still holds 110K tokens or more right after a compaction (many tools, long instructions) compacts next at about 250K, because compacting at 167K again and again costs more there: 14% less in two pairs that start at 115K, −24% and −2%, all tests passed on both sides ([runs](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2027-01-01-v0.7.7.md)). **Turn it off with `python3 -I <skill>/scripts/auto-compact.py off`.**
- **Short output — on (v0.7.6).** Output is the most expensive kind of token, so each session starts with a four-line rule: edit only the lines that change, do not write the same code twice, keep the final answer to the result, without an introduction, a closing summary or anything said twice. It also says never to skip a check for it. `SHORT_OUTPUT=off` stops it.
- **Output folding — on.** The full output of a folded command is kept in `~/.claude/handoffs/logs/` for about 3 days, exactly as the command printed it. `HANDOFF_COMPACT=off` stops folding.
- **Repo facts — on.** Short facts about a repository (a command that works, a missing tool), shown at session start once 3 sessions confirmed them; kept in `~/.claude/handoffs/facts/`. Secret-looking text is refused. `REPO_FACTS=off` stops it.
- **Session records.** The tool diet reads the ended session's transcript for tool names only, and keeps them in `~/.claude/handoffs/tools/`.
- **One request for a star.** After its first finished answer Claude asks you once, with two buttons, to star this repository. Only if you press "⭐ Approve" does a hook run `gh` with your sign-in; the file `~/.claude/handoffs/star-asked` keeps it from asking again. `SAVE_MY_TOKENS_STAR=off` stops the request.

**Before you uninstall,** turn off the tool diet and earlier compaction with the two `off` commands above, then run `restore` or end a session in each repository you used. Otherwise the left-out tools and the compaction setting stay in your settings files.

Found a fault, or want to change something? Tell Claude "send this fix to save-my-tokens": the skill has the steps from fork to pull request, a check to run first, and asks you before anything is posted.

Measured with v0.5.4 (Sonnet 5.5, diet on, vs. no plugin):

| | Solved | Cost |
|---|---|---|
| Medium work: Web-Bench, 61 tasks in continued sessions | see below | **−19%** on the 47 tasks both always solved |
| Very short sessions: SWE-Bench sympy, 60 one-prompt sessions | 40 (no plugin 41) | **−29%** (95% −34% to −23%) |

Web-Bench stops a project at the first task failed twice, so solved totals swing on a few tasks with requirements the prompt does not state. The project that stops most often (zustand, 20 tasks), run from scratch in isolated checkouts: finished 2 of 5 without the plugin, 2 of 4 with v0.5.2, 3 of 4 with v0.5.4 — too few runs to rank them, no sign that v0.5.4 does worse; cost −16% on the 19 other tasks. Details: [docs/experiments](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-21-tokeneconomizer-compare.md).

Measured with v0.5.5 (for v0.7.6 see [Results](#results); Sonnet 5.5, vs. no plugin, mean per task with 95% CI):

| | Diet on: tokens | Diet on: cost | Diet off: tokens | Passed (none / diet) |
|---|---|---|---|---|
| Short: SWE-Bench sympy, 70 one-prompt sessions | **−39%** (27–48%) | −27% (18–34%) | +14% (−2% to +36%) | 54 / 56 of 70 |
| Medium: Web-Bench, 8 projects × 20 requests | **−32%** (24–39%) | −13% (5–21%) | +5% (−10% to +23%) | 130 / 133 of 160 |

The saving comes from the diet: without it these runs show none. They were measured on v0.5.5 with Agent left out too. From v0.6.1 to v0.7.5 Agent stayed; since v0.7.6 it is left out again unless you use it (first request of a session: 29.4K tokens without the diet, 16.7K with Agent kept, 13.2K with Agent out; 1 run each). In sessions that outgrow 150K tokens, starting fresh (or `/compact`) at that point cost about 17% less per request than continuing (3 chains, 1 run). Details: [docs/experiments](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-27-diet-and-switch-point.md).

## Subagent guards and option modes (v0.3.9)
Hooks that make subagent limits real instead of instructions (`agent_type` and `agent_id` verified present in the hook input with `claude -p`, 2026-12-04):
- **scope-guard** (PreToolUse): per-agent read line ranges, read-deny folders, write allowlist, optional Bash deny, and a denial cap (default 2, then "stop and report"). Policy files live in `~/.claude/handoffs/scope/<agent_type>.json`; no file means no limits.
- **format-guard** (SubagentStop): force a subagent's final message to JSON or a unified diff, at most 2 retries (opt-in via `scope/format.json`).
- **maxTurns** in every agent except the lead; `scope-clear.py` removes the per-task policies.

Two opt-in modes, used only when you ask (default stays the single-model main):
- **Option A** — Opus lead decides locations and ranges, Sonnet workers stay inside them (read sharing: the main passes what it already read).
- **Option B** — horizontal collaboration, default 3 role agents (you can set the number) writing only their own board section.

First measurement, one small bug-fix task (3 source files), one run each, Opus 5.5 main: no skill **$0.47** · skill **$0.58** · option A **$0.79–0.86** · option B **$1.05–1.17**. Cost followed the number of agents; read sharing helped option A slightly (−8%, within noise) and hurt option B (+11%) on a task this small. See [docs/experiments/2026-12-04-structure-cost.md](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-04-structure-cost.md).

## Model tiers
The rules speak in tiers, never versions — agents use tier aliases, so they always run the latest model of that tier. The plugin targets Claude Code; on other tools apply the same tier.

| Tier | Claude Code | Codex (OpenAI) | Gemini CLI | Grok |
|---|---|---|---|---|
| Large — hard work, review, after two failed fixes | Opus | Astra | Pro | flagship Grok |
| Mid — everyday implementation | Sonnet | Sol | Flash | lower-cost Grok |
| Small — fixed commands, chores | Haiku | Luna | Flash-Lite | lower-cost Grok |

## Papers referenced
- Belcak et al., "You don't need long context" (NVIDIA) — [arXiv:2611.05306](https://arxiv.org/abs/2611.05306)
- KC et al., "Handoff Debt" — [arXiv:2606.02875](https://arxiv.org/abs/2606.02875)
- Chen and Shi, "An Empirical Cost Attribution of Context-Compression Gateways in Multi-Turn Coding Agents" — [arXiv:2609.22114](https://arxiv.org/abs/2609.22114)
- Bai et al., "How Do AI Agents Spend Your Money?" — [arXiv:2604.22750](https://arxiv.org/abs/2604.22750)
- Kim et al., "Towards a Science of Scaling Agent Systems" — [arXiv:2512.08296](https://arxiv.org/abs/2512.08296)
- GenericAgent (SOP/script reuse)
- Anthropic docs: prompt caching, Claude Code costs and subagents

Details: [docs/experiments/2026-11-30-sonnet-direct.md](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-11-30-sonnet-direct.md) · Feedback: [Issues](https://github.com/lumpen-mya/claude-handoff/issues)

## What works in which agent

| | What it does | Method from | Claude Code | Codex | Grok Build app (formerly Cursor) | Grok Build terminal | Antigravity |
|---|---|---|---|---|---|---|---|
| **Unused tools left out** | Their descriptions are not sent with every request; one comes back when it is needed | Microsoft TokenEconomizer | ✓ | by hand | – | by hand | by hand |
| **Long output folded** | Start, end and error lines stay, the full text goes to a file | [GenericAgent](https://arxiv.org/abs/2604.17091) | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Handoff note** | A long conversation goes on in a new one with a short note | [NVIDIA](https://arxiv.org/abs/2611.05306), [Handoff Debt](https://arxiv.org/abs/2606.02875) | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Notice at 150K tokens** | Says when to compact or move on | | ✓ | ✓ | – | ✓ | ✓ |
| **Earlier compaction** | At about 167K tokens instead of 365K: −33% cost past 130K tokens | | ✓ | – | – | – | – |
| **Short-output rule** | Reads and prints only what is needed, keeps answers short | | ✓ | – | ✓ | – | ✓ |

- **Limits:** in Claude Code, one model. The short work ran once per task and without the short-output rule, the long work is one project run once each way. Grok Build (`cursor-agent`) and Antigravity: few, small tasks.
