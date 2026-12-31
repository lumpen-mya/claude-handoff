# save-my-tokens

> Formerly the `handoff` plugin. The repo keeps its name (`claude-handoff`) so existing links still work.

**Up to 51% fewer tokens and 32% lower cost in Claude Code, with about as many tasks solved.** This plugin leaves out the tools you do not use and gives one back the moment it is needed, folds long output, and keeps long conversations small: they compact earlier, or move to a fresh session with a short note. It works with whatever model you use. Parts of it also work in [Codex](https://github.com/lumpen-mya/claude-handoff/blob/main/codex/README.md), [Cursor](https://github.com/lumpen-mya/claude-handoff/blob/main/cursor/README.md), [Grok Build](https://github.com/lumpen-mya/claude-handoff/blob/main/grok/README.md) and [Antigravity](https://github.com/lumpen-mya/claude-handoff/blob/main/antigravity/README.md).

In Korean, with pictures: [tokens.lumpen.fyi](https://tokens.lumpen.fyi)

![license](https://img.shields.io/badge/license-MIT-blue) ![status](https://img.shields.io/badge/status-experimental%20v0.7.6-orange) ![claude code](https://img.shields.io/badge/Claude%20Code-plugin-8A2BE2)

```
claude plugin marketplace add lumpen-mya/claude-handoff && claude plugin install save-my-tokens@claude-handoff
```

## Results

**Benchmarks** — v0.7.6 against no plugin, Claude Sonnet 5.5, one run per task, all tasks added up (95% CI):

| | Tokens | Cost | Solved |
|---|---|---|---|
| Short: 70 SWE-Bench tasks (sympy), one prompt each | 11.69M → 5.68M, **−51%** (45–58%) | $5.06 → $3.45, **−32%** (25–38%) | 55 → 55 of 70 |
| Long: 8 Web-Bench projects × 20 requests | 13.67M → 8.97M, **−34%** (30–38%) | $5.05 → $4.06, **−20%** (16–23%) | 131 → 125 of 160 |

- **Where it comes from.** Mostly from leaving out unused tools, which works in Claude Code only. In a long session those tokens are mostly cache reads, the cheapest kind: there the tools alone saved 22% of the tokens but no clear part of the cost. The rest is the short-output rule, new in v0.7.6.
- **The short row was measured without that rule.** On short tasks it made no clear difference (cost −4%, −11% to +3%).
- **Why 125 and not 131.** One project, `draw`, went wrong at request 5, and the later requests build on that (16 → 8 with the rule). In 8 repeats each, the same happened once with the rule and once without, so we take it for chance. The other seven projects went from 115 to 117.
- **If you use subagents,** Agent stays in and the saving is smaller. Without the short-output rule: −35% tokens and −20% cost on the short tasks, −16% tokens and no clear cost difference on the long ones.
- The runs with the plugin were made a few hours after the runs without it.

**Very long conversations** — neither suite above grows past 90K tokens. In 3 conversations of 120 to 140 requests, run twice, compacting at about 167K tokens instead of Claude Code's default of about 365K cut the cost by **33%** (22–42%) after the first 130K tokens, and by 24% over the whole conversation. Solved: 304 → 299 of 399, no clear difference. The first run solved 10 fewer, 9 of them in one project, so everything was run again; the second solved 5 more. All numbers: [v0.7.6 runs](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-31-v0.7.6.md).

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
3. At a task boundary (committed, or moving to another task): continue in the same session while the context is under ~150K tokens; above it, write the handoff note and start a fresh session. If you just go on, the conversation compacts by itself at about 167K.
4. Idle over an hour → fresh session (the cache has expired); a hook warns once.
5. Keep tool results small: read ranges, send long output to a file, and the plugin's built-in Bash hook folds long output to head, tail and error lines with the full log path (RTK-style, no extra binary; every permission mode, measured −71% on one project).
6. Decide where each task runs: here (quick things, the follow-up to what you just found), a subagent (a piece you need back now), or its own session (a self-contained task; parallel only when files do not overlap). A new session is always fresh — no shared context — and gets a brief in a fixed 8-part form (task, where, done when, decisions, known and tried, do not touch, read first, report result first). You choose for the tasks you name; nothing Claude proposes starts without your OK.

Codex: the plugin installs there too, with output folding and the context, idle and repeated-failure notices; agents and the automatic tool diet are Claude Code only. What it saves with GPT there is not measured yet — see [codex/](https://github.com/lumpen-mya/claude-handoff/blob/main/codex/README.md).

Grok Build: the same, installed with `grok plugin install`, or taken over from Claude Code without a step of its own — see [grok/](https://github.com/lumpen-mya/claude-handoff/blob/main/grok/README.md).

Antigravity (`agy`, Gemini models): the same, installed with `agy plugin install`. Four small tasks, twice each: −63% input tokens, −20% without the largest task — see [antigravity/](https://github.com/lumpen-mya/claude-handoff/blob/main/antigravity/README.md).

Cursor: output folding, the short rules and the skill; copy the plugin folder to `~/.cursor/plugins/local/`. Four small tasks with GPT-6.2 Sol: about −11% estimated cost, +5% on the shortest one; not measured on real projects — see [cursor/](https://github.com/lumpen-mya/claude-handoff/blob/main/cursor/README.md).

## What it records and changes on your machine (v0.7.6)
Everything is local: no hook makes a network or model call, except the star you approve yourself (below). The parts that write files or settings are below. `<skill>` stands for `~/.claude/plugins/cache/claude-handoff/save-my-tokens/<version>/skills/save-my-tokens`; you can also just ask Claude, for example "turn the tool diet off".
- **Tool diet — on by default (v0.6.1).** Definitions of unused built-in tools are re-sent with every request, so sessions start without the optional ones (Skill, WebSearch, Workflow, Cron…, Monitor, worktree tools, …) and Claude keeps only their names. When one is needed, Claude gives it back itself, in the same session, without asking; it then stays in that repository, as does any tool used in the last 2 sessions. **Subagents (Agent) are left out the same way since v0.7.6, with one difference:** Agent cannot come back while the session runs. Ask for subagents, and Claude gives it back and tells you to open the conversation again (`claude --continue`) or to start a new one. Opening it again keeps the conversation, but writes its cache once more. How: when a session ends, the names go to `permissions.deny` in `<repo>/.claude/settings.local.json`, and that file to `.git/info/exclude`. A session's tool list is fixed at launch, so the first session in a new folder still has every tool; `python3 -I <skill>/scripts/tool-diet.py seed <folder …>` skips that wait. To always keep Agent: `python3 -I <skill>/scripts/tool-diet.py agent on` (about 3K more tokens per request; two measurements: 2.8K and 3.5K), or tell Claude "always keep Agent"; `agent off` always leaves it out, `agent auto` is the default. All three count from the next session. Outside git it uses the nearest folder with a `.claude` directory; your home folder never is. It only ever denies tools, never allows any, and leaves your own rules alone. **Turn it off with `python3 -I <skill>/scripts/tool-diet.py off`;** each repository gets its tools back when its next session ends, or at once with `restore`.
  - With Skill left out, Claude still finds your own and plugin skills: it gets their names, and their descriptions stay in a file it opens only when a request matches. Skills bundled with Claude Code or claude.ai are not in that file: type `/name`, or restore Skill.
  - Also `python3 -I <skill>/scripts/tool-diet.py show` · `restore [Tool …]` (inside the repository)
- **Earlier compaction — on (v0.7.6).** With a large context window Claude Code compacts by itself only at about 365K tokens, and until then every request reads all of that again. The first session with the plugin sets `autoCompactWindow` to 200,000 in your Claude Code settings (`~/.claude/settings.json`), so it compacts at about 167K, after the notice at 150K. It does this once, for all your projects, and not if you have chosen anything about compaction yourself; `/autocompact` still changes it. The plugin also tells Claude Code what the summary must keep, as in its handoff note: your requests and lasting instructions, decisions, paths and commands, what was checked, what is still running, failed attempts and the next step; what you write after `/compact` comes first. Measured: 33% less cost in very long conversations, about as many tasks solved ([Results](#results)). Compacting still drops detail, and those conversations were rows of small projects; for one long task that needs every earlier step you may want it later. **Turn it off with `python3 -I <skill>/scripts/auto-compact.py off`.**
- **Short output — on (v0.7.6).** Output is the most expensive kind of token, so each session starts with a four-line rule: edit only the lines that change, do not write the same code twice, keep the final answer to the result. It also says never to skip a check for it. `SHORT_OUTPUT=off` stops it.
- **Output folding — on.** The full output of a folded command is kept in `~/.claude/handoffs/logs/` for about 3 days, exactly as the command printed it. `HANDOFF_COMPACT=off` stops folding.
- **Repo facts — on.** Short facts about a repository (a command that works, a missing tool), shown at session start once 3 sessions confirmed them; kept in `~/.claude/handoffs/facts/`. Secret-looking text is refused. `REPO_FACTS=off` stops it.
- **Session records.** The tool diet reads the ended session's transcript for tool names only, and keeps them in `~/.claude/handoffs/tools/`.
- **One request for a star.** After its first finished answer Claude asks you once, with two buttons, to star this repository. Only if you press "⭐ Approve" does a hook run `gh` with your sign-in; the file `~/.claude/handoffs/star-asked` keeps it from asking again. `SAVE_MY_TOKENS_STAR=off` stops the request.

**Before you uninstall,** turn off the tool diet and earlier compaction with the two `off` commands above, then run `restore` or end a session in each repository you used. Otherwise the left-out tools and the compaction setting stay in your settings files.

Found a fault, or want to change something? Tell Claude "send this fix to save-my-tokens": the skill has the steps from fork to pull request, a check to run first, and asks you before anything is posted.

Measured with v0.5.4 (Sonnet 5.5, diet on, vs. no plugin):

| | Solved | Cost |
|---|---|---|
| Long work: Web-Bench, 61 tasks in continued sessions | see below | **−19%** on the 47 tasks both always solved |
| Very short sessions: SWE-Bench sympy, 60 one-prompt sessions | 40 (no plugin 41) | **−29%** (95% −34% to −23%) |

Web-Bench stops a project at the first task failed twice, so solved totals swing on a few tasks with requirements the prompt does not state. The project that stops most often (zustand, 20 tasks), run from scratch in isolated checkouts: finished 2 of 5 without the plugin, 2 of 4 with v0.5.2, 3 of 4 with v0.5.4 — too few runs to rank them, no sign that v0.5.4 does worse; cost −16% on the 19 other tasks. Details: [docs/experiments](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-21-tokeneconomizer-compare.md).

Measured with v0.5.5 (for v0.7.6 see [Results](#results); Sonnet 5.5, vs. no plugin, mean per task with 95% CI):

| | Diet on: tokens | Diet on: cost | Diet off: tokens | Passed (none / diet) |
|---|---|---|---|---|
| Short: SWE-Bench sympy, 70 one-prompt sessions | **−39%** (27–48%) | −27% (18–34%) | +14% (−2% to +36%) | 54 / 56 of 70 |
| Long: Web-Bench, 8 projects × 20 requests | **−32%** (24–39%) | −13% (5–21%) | +5% (−10% to +23%) | 130 / 133 of 160 |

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

---

## 한국어

**Claude Code 토큰은 최대 51%, 비용은 최대 32% 줄고, 푸는 문제 수는 거의 그대로입니다.** 안 쓰는 도구는 빼 두었다가 필요하면 바로 되살리고, 긴 출력은 접습니다. 길어진 대화는 일찍 압축하거나 짧은 인수인계 노트로 새 세션에 옮깁니다. 모델은 쓰던 그대로 쓰면 됩니다. 소개 페이지: [tokens.lumpen.fyi](https://tokens.lumpen.fyi)

**벤치마크** (v0.7.6과 플러그인 없음 비교, Claude Sonnet 5.5, 과제마다 1회, 모든 과제의 합계, 괄호는 95% 신뢰구간)

| | 토큰 | 비용 | 해결 |
|---|---|---|---|
| 짧은 작업: SWE-Bench sympy 70과제, 프롬프트 1개씩 | 1,169만 → 568만, **−51%** (45~58%) | $5.06 → $3.45, **−32%** (25~38%) | 70개 중 55 → 55 |
| 긴 작업: Web-Bench 프로젝트 8개 × 요청 20개 | 1,367만 → 897만, **−34%** (30~38%) | $5.05 → $4.06, **−20%** (16~23%) | 160개 중 131 → 125 |

- **어디서 줄었나**: 대부분 안 쓰는 도구를 뺀 덕분이고, 이 기능은 Claude Code에서만 됩니다. 긴 세션에서 이렇게 줄어드는 토큰은 대부분 가장 싼 캐시 읽기라서, 도구만 뺐을 때는 토큰이 22% 줄어도 비용 차이는 뚜렷하지 않았습니다. 나머지는 v0.7.6에 새로 넣은 짧은 출력 규칙에서 나옵니다.
- **짧은 작업은 이 규칙 없이 쟀습니다**: 짧은 작업에서는 규칙의 효과가 뚜렷하지 않았습니다(비용 −4%, −11%~+3%).
- **긴 작업에서 6개를 덜 푼 이유**: `draw` 프로젝트가 요청 5에서 틀리면서 그 위에 쌓는 요청들도 틀렸습니다(규칙을 넣은 뒤 16 → 8). 규칙을 넣고 8번, 빼고 8번 다시 해 보니 둘 다 1번씩 같은 곳에서 틀려서 우연으로 봅니다. 나머지 일곱 프로젝트는 115개에서 117개로 늘었습니다.
- **서브에이전트를 쓰는 저장소**: Agent가 남아서 절약이 작아집니다. 짧은 출력 규칙 없이 쟀을 때 짧은 작업은 토큰 −35%, 비용 −20%였고, 긴 작업은 토큰 −16%에 비용 차이는 뚜렷하지 않았습니다.
- 플러그인을 켠 쪽은 끈 쪽보다 몇 시간 뒤에 쟀습니다.

**아주 긴 대화**: 위의 두 작업은 9만 토큰을 넘지 않습니다. 그래서 요청 120~140개를 이어서 하는 대화 3개를 두 번씩 따로 쟀습니다. Claude Code 기본값인 약 36만 5천 토큰 대신 약 16만 7천에서 압축하니, 13만 토큰을 넘은 뒤의 비용이 **33%**(22~42%) 줄었습니다. 대화 전체로는 24%입니다. 푼 문제는 399개 중 304개에서 299개로, 뚜렷한 차이가 없었습니다. 첫 번째에는 10개를 덜 풀었고 그중 9개가 한 프로젝트여서 전부 다시 쟀는데, 두 번째에는 5개를 더 풀었습니다. 전체 수치: [v0.7.6 실험 기록](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-31-v0.7.6.md)

**실제 작업** (실제 세션의 요청 30개를 15회 재생, 같은 시작 커밋, 모두 Opus 메인. 작업 경계마다 새 세션을 열던 v0.3.5로 잰 값입니다. v0.5.0부터는 약 15만 토큰 아래면 이어 가는데, 그 방식으로는 다시 재지 않았습니다)

| | 작업 전부 완료 | 비용 (완료한 회차) | 시간 |
|---|---|---|---|
| 플러그인 없음 | 13/15 | $19.85 | 35분 |
| **플러그인 적용** | **15/15** | **$13.85 — ×0.68 (95% 신뢰구간 0.59~0.78), 13회 모두 더 쌈** | 34분 |

요청 하나를 구현하지 않고 넘어간 회차(저장소 두 곳을 함께 바꾸는 일에서 범위만 되묻고 멈춤)는 비용 비교에서 뺐습니다. 타입체크·테스트는 모든 회차가 통과했습니다.

**통제 실험** (작업 크기 7가지, 크기마다 30쌍. Opus 리드는 10쌍씩, 가장 어려운 구현만 30쌍. Opus 5.5 단독 대비, 숨긴 테스트 채점): Sonnet 메인 직접 ×0.38~0.63·품질 같음, Sonnet 메인→Sonnet 리드 ×0.42~0.78·경계 조건 누락, Sonnet 메인→Opus 리드 큰 구현 두 크기에서 ×1.38·×1.52, 나머지 다섯에서 ×0.45~0.68.

실제 작업과 통제 실험은 Claude Code에서 프론트엔드 작업으로만 쟀습니다. 아래 v0.5.4 벤치마크에는 파이썬 라이브러리(sympy)와 Express 서버도 들어 있습니다.

**규칙**
1. 메인이 쓰던 모델로 직접 일합니다. 작은 모델은 같은 수정이 2번 실패하거나 요청이 있을 때만 큰 모델로 올립니다.
2. 리드는 사유가 있을 때만(`리드 사유:`), 훅이 강제합니다.
3. 작업 경계에서(커밋했거나 다른 작업으로 넘어갈 때) 맥락이 약 15만 토큰 아래면 같은 세션에서 이어 가고, 넘으면 인수인계 노트를 쓰고 새 세션으로 넘어갑니다. 그대로 이어 가면 약 16만 7천 토큰에서 자동으로 압축합니다.
4. 1시간 넘게 쉬면 새 세션(캐시 만료). 훅이 한 번 알립니다.
5. 도구 결과를 작게: 필요한 구간만 읽고, 긴 출력은 파일로. 플러그인에 든 Bash 훅이 긴 출력을 앞·뒤·오류 줄과 전체 로그 경로로 접습니다(RTK와 같은 일, 별도 설치 없음. 모든 권한 모드, 한 프로젝트 실측 −71%).
6. 일마다 어디서 할지 정합니다: 여기(빠른 일, 방금 찾은 것의 후속), 서브에이전트(지금 결과가 필요한 일부), 새 세션(그 자체로 끝나는 일, 파일이 겹치지 않을 때만 병렬). 새 세션은 언제나 맥락을 공유하지 않고 시작하며, 지시문은 정해진 8칸 양식(할 일·위치·완료 기준·결정·알아낸 것·건드리지 말 것·먼저 읽을 것·결과 먼저 보고)으로 씁니다. 직접 시킨 일은 어디서 할지 직접 고르고, Claude가 제안한 일은 허락하기 전에는 시작하지 않습니다.

**다른 도구에서 쓰기** — 일부 기능만 됩니다. 서브에이전트와 자동 도구 정리는 Claude Code 전용입니다.
- **Codex**: 긴 출력 접기, 맥락·휴식·반복 실패 알림. GPT에서 얼마나 줄어드는지는 아직 재지 않았습니다. [codex/](https://github.com/lumpen-mya/claude-handoff/blob/main/codex/README.md)
- **Cursor**: 긴 출력 접기, 짧은 규칙, 스킬. 플러그인 폴더를 `~/.cursor/plugins/local/`에 복사합니다. GPT-6.2 Sol로 작은 과제 4개를 재니 추정 비용 약 −11%, 가장 짧은 과제는 +5%였습니다. 실제 프로젝트에서는 재지 않았습니다. [cursor/](https://github.com/lumpen-mya/claude-handoff/blob/main/cursor/README.md)
- **Grok Build**: Codex와 같은 기능. `grok plugin install`로 설치합니다. [grok/](https://github.com/lumpen-mya/claude-handoff/blob/main/grok/README.md)
- **Antigravity**(`agy`, Gemini): Codex와 같은 기능. `agy plugin install`로 설치합니다. 작은 과제 4개를 2회씩 재니 입력 토큰 −63%, 가장 큰 과제를 빼면 −20%였습니다. [antigravity/](https://github.com/lumpen-mya/claude-handoff/blob/main/antigravity/README.md)

**내 컴퓨터에 기록하고 바꾸는 것 (v0.7.6)** — 모두 로컬에서만 동작하고, 훅은 네트워크나 모델을 호출하지 않습니다(직접 승인한 별 누르기만 예외, 아래). `<스킬 폴더>`는 `~/.claude/plugins/cache/claude-handoff/save-my-tokens/<버전>/skills/save-my-tokens`입니다. 명령 대신 Claude에게 「도구 정리 꺼 줘」처럼 말해도 됩니다.
- **도구 정리 (기본 켜짐, v0.6.1)**: 안 쓰는 기본 도구의 설명도 매 요청마다 다시 전송됩니다. 그래서 필수가 아닌 도구(Skill, WebSearch, Workflow, Cron, Monitor, 워크트리 도구 등)는 빼고 시작하고, Claude는 이름만 알고 있습니다. 필요해지면 Claude가 묻지 않고 같은 세션에서 스스로 되살리며, 되살린 도구와 최근 2세션 안에 쓴 도구는 그 저장소에 계속 남습니다. **v0.7.6부터는 서브에이전트(Agent)도 똑같이 빼는데, 한 가지가 다릅니다.** Agent는 진행 중인 세션에는 돌아오지 못합니다. 서브에이전트를 쓰라고 하면 Claude가 되살린 뒤, 대화를 다시 열거나(`claude --continue`) 새로 시작하라고 알려 줍니다. 다시 열면 대화 내용은 그대로지만 캐시를 한 번 새로 씁니다. 세션이 끝날 때 `<저장소>/.claude/settings.local.json`의 `permissions.deny`에 이름을 넣고, 이 파일을 `.git/info/exclude`에 추가하는 방식입니다. 도구 목록은 세션을 열 때 정해지므로 처음 쓰는 폴더의 첫 세션에는 모든 도구가 있습니다. 기다리지 않으려면 `python3 -I <스킬 폴더>/scripts/tool-diet.py seed <폴더 …>`를 쓰세요. Agent를 항상 두려면 `python3 -I <스킬 폴더>/scripts/tool-diet.py agent on`을 실행하거나 Claude에게 「Agent는 항상 둬」라고 하면 됩니다(요청마다 약 3K 토큰이 늘어납니다. 두 번 재서 2.8K와 3.5K). `agent off`는 항상 빼기, `agent auto`는 기본값입니다. 셋 다 다음 세션부터 적용됩니다. git 저장소가 아니면 `.claude` 폴더가 있는 가장 가까운 폴더를 기준으로 삼고, 홈 폴더에는 적용하지 않습니다. 도구를 막기만 하고 권한을 늘리지 않으며, 직접 넣은 규칙은 건드리지 않습니다. **끄기: `python3 -I <스킬 폴더>/scripts/tool-diet.py off`** 도구는 저장소마다 다음 세션이 끝날 때 돌아오고, `restore`를 쓰면 바로 돌아옵니다.
  - Skill이 빠져도 직접 설치한 스킬과 플러그인 스킬은 Claude가 찾아 씁니다. 이름만 알려 주고, 설명은 파일에 두었다가 요청에 맞을 때만 엽니다. Claude Code와 claude.ai에 딸려 오는 스킬은 이 파일에 없으니 `/이름`으로 부르거나 Skill을 되살리세요.
  - 그 밖에 `python3 -I <스킬 폴더>/scripts/tool-diet.py show` · `restore [도구 …]` (저장소 안에서)
- **빠른 자동 압축 (켜짐, v0.7.6)**: 맥락이 큰 모델에서 Claude Code는 약 36만 5천 토큰이 되어야 스스로 압축하고, 그때까지 요청마다 그 내용을 전부 다시 읽습니다. 그래서 플러그인을 켠 첫 세션에서 Claude Code 설정(`~/.claude/settings.json`)의 `autoCompactWindow`를 200,000으로 바꿉니다. 그러면 15만 토큰 알림이 뜬 다음 약 16만 7천에서 압축합니다. 이 값은 한 번만 쓰고 모든 프로젝트에 적용되며, 압축 설정을 직접 정해 두었다면 건드리지 않습니다. `/autocompact`로 언제든 바꿀 수 있습니다. 압축 요약에 꼭 남길 것도 인수인계 노트처럼 알려 줍니다. 요청과 계속 지킬 지시, 결정, 경로와 명령, 확인한 것, 아직 돌고 있는 것, 실패한 방법, 다음 할 일입니다. `/compact` 뒤에 직접 쓴 내용이 있으면 그것을 따릅니다. 아주 긴 대화에서 비용이 33% 줄고 푼 문제 수는 비슷했습니다(위 「벤치마크」). 그래도 세부 내용은 줄어들고, 잰 대화는 작은 프로젝트를 이어서 하는 것이었습니다. 앞 과정을 모두 기억해야 하는 하나의 긴 작업이라면 더 늦추는 편이 나을 수 있습니다. **끄기: `python3 -I <스킬 폴더>/scripts/auto-compact.py off`**
- **짧은 출력 (켜짐, v0.7.6)**: 출력은 가장 비싼 토큰이라 세션을 네 줄짜리 규칙과 함께 시작합니다. 바뀌는 줄만 고치고, 같은 코드를 두 번 쓰지 않고, 마지막 답은 결과 위주로 짧게 하라는 내용입니다. 이 때문에 확인을 건너뛰지는 말라고도 적혀 있습니다. `SHORT_OUTPUT=off`로 끕니다.
- **출력 접기 (켜짐)**: 접은 명령의 전체 출력은 `~/.claude/handoffs/logs/`에 나온 그대로 사흘쯤 남습니다. `HANDOFF_COMPACT=off`로 끕니다.
- **저장소 사실 (켜짐)**: 되는 명령이나 없는 도구 같은 짧은 사실을 세션 3곳에서 확인하면, 다음부터 세션을 시작할 때 보여 줍니다. `~/.claude/handoffs/facts/`에 저장하고 비밀값처럼 보이는 글은 거부합니다. `REPO_FACTS=off`로 끕니다.
- **세션 기록**: 도구 정리는 끝난 세션 기록에서 도구 이름만 읽어 `~/.claude/handoffs/tools/`에 남깁니다.
- **별 한 번 부탁하기**: 첫 답을 마친 뒤 이 저장소에 별을 눌러 달라고 버튼 두 개로 한 번만 부탁합니다. "⭐ 승인"을 눌렀을 때만 훅이 내 `gh` 로그인으로 누르고, `~/.claude/handoffs/star-asked` 파일을 남겨 다시 부탁하지 않습니다. `SAVE_MY_TOKENS_STAR=off`면 부탁하지 않습니다.

**플러그인을 지우기 전에** 도구 정리와 빠른 자동 압축을 위의 `off` 명령으로 끄고, 쓰던 저장소마다 `restore`를 실행하거나 세션을 한 번 끝내세요. 그냥 지우면 빼 둔 도구와 압축 설정이 설정 파일에 그대로 남습니다.

문제를 찾았거나 고치고 싶은 것이 있으면 Claude에게 "이 고침을 save-my-tokens에 보내 줘"라고 하세요. 포크부터 PR까지의 순서와 올리기 전 검사가 스킬에 들어 있고, 무엇이든 올리기 전에 먼저 묻습니다.

v0.5.4로 잰 결과 (Sonnet 5.5, 도구 정리 켬, 플러그인 없을 때와 비교):

| | 해결 | 비용 |
|---|---|---|
| 큰 작업: Web-Bench 61과제, 세션을 이어감 | 아래 설명 | 둘 다 항상 푼 47과제에서 **−19%** |
| 아주 짧은 세션: SWE-Bench sympy, 프롬프트 1개짜리 60세션 | 40 (플러그인 없음 41) | **−29%** (95% −34%~−23%) |

Web-Bench는 한 과제를 두 번 실패하면 그 프로젝트를 멈춥니다. 그래서 설명에 없는 조건이 있는 몇 과제에 해결 개수가 크게 흔들립니다. 가장 자주 멈추는 프로젝트(zustand 20과제)를 채점 환경을 분리해 처음부터 여러 번 돌리면, 끝까지 푼 횟수는 플러그인 없음 5번 중 2번, v0.5.2 4번 중 2번, v0.5.4 4번 중 3번입니다. 순위를 매기기에는 적은 횟수지만 v0.5.4가 더 못 푼다는 징후는 없고, 나머지 19과제 비용은 −16%입니다.

v0.5.5로 잰 결과 (v0.7.6 수치는 위 「벤치마크」에 있습니다. Sonnet 5.5, 플러그인 없을 때와 비교, 과제당 평균과 95% 오차 범위):

| | 도구 정리 켬: 토큰 | 도구 정리 켬: 비용 | 도구 정리 끔: 토큰 | 통과 (없음 / 켬) |
|---|---|---|---|---|
| 짧은 작업: SWE-Bench sympy, 프롬프트 1개짜리 70세션 | **−39%** (27~48%) | −27% (18~34%) | +14% (−2%~+36%) | 70개 중 54 / 56 |
| 긴 작업: Web-Bench 프로젝트 8개 × 요청 20개 | **−32%** (24~39%) | −13% (5~21%) | +5% (−10%~+23%) | 160개 중 130 / 133 |

절약은 도구 정리에서 나옵니다. 도구 정리 없이는 절약이 나타나지 않았습니다. 이 수치는 Agent까지 뺀 v0.5.5로 잰 값입니다. v0.6.1~v0.7.5에서는 Agent를 남겼고, v0.7.6부터는 쓰지 않으면 다시 뺍니다(세션 첫 요청: 도구 정리 없음 29.4K, Agent를 남기면 16.7K, Agent까지 빼면 13.2K 토큰, 각 1회). 맥락이 15만 토큰을 넘는 긴 세션에서는, 그 시점에 새 세션으로 넘기거나 `/compact`하면 계속 이어 갈 때보다 요청당 비용이 약 17% 적었습니다(긴 대화 3개, 1회). 자세한 내용: [docs/experiments](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-27-diet-and-switch-point.md).

**서브에이전트 가드와 옵션 모드 (v0.3.9)** — 지시였던 제한을 훅으로 강제합니다(훅 입력에 `agent_type`·`agent_id`가 들어오는 것을 `claude -p`로 확인). scope-guard(에이전트별 읽기 줄 범위·읽기 금지·쓰기 허용·Bash 금지·거부 2회 상한), format-guard(최종 출력 JSON·diff 강제, 선택), 리드 외 에이전트의 `maxTurns`. 옵션 A(Opus 리드가 범위를 정하고 Sonnet 워커)와 옵션 B(역할 에이전트 3명 기본, 인원 지정 가능 수평 협업)는 요청할 때만 씁니다. 작은 작업으로 한 번 재니 스킬 없이 $0.47, 스킬만 $0.58, 옵션 A $0.79~0.86, 옵션 B $1.05~1.17로, 에이전트가 많을수록 비용이 늘었습니다. 자세한 내용은 [docs/experiments/2026-12-04-structure-cost.md](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-04-structure-cost.md).

**모델 등급** — 규칙은 버전이 아니라 등급으로 적고, 에이전트는 등급 별칭을 써서 항상 그 등급의 최신 모델로 돕니다. 플러그인은 Claude Code용이며, 다른 도구에서는 같은 등급을 쓰면 됩니다.

| 등급 | Claude Code | Codex (OpenAI) | Gemini CLI | Grok |
|---|---|---|---|---|
| 큰 모델 — 어려운 작업, 검토, 2번 실패 후 | Opus | Astra | Pro | 최상위 Grok |
| 중간 — 일상 구현 | Sonnet | Sol | Flash | 저가형 Grok |
| 작은 모델 — 고정 명령, 잡일 | Haiku | Luna | Flash-Lite | 저가형 Grok |

참고 논문은 위 "Papers referenced"와 같습니다.

## License
MIT
