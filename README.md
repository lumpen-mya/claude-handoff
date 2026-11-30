# claude-handoff

**Spend less per task without losing quality — on whatever model you use.** A Claude Code plugin built from measurement: the main session does the work itself, subagent leads are used only when there is a reason, and state is carried in markdown handoff notes so a fresh session can pick up at task boundaries.

![license](https://img.shields.io/badge/license-MIT-blue) ![status](https://img.shields.io/badge/status-experimental%20v0.3.5-orange) ![claude code](https://img.shields.io/badge/Claude%20Code-plugin-8A2BE2)

**Install (one line, in your terminal):**
```
claude plugin marketplace add lumpen-mya/claude-handoff && claude plugin install handoff@claude-handoff
```
Or tell Claude: *"install the lumpen-mya/claude-handoff plugin"*. Keep your own model. Optionally copy `examples/settings.json` (1-hour prompt cache) to `~/.claude/settings.json`, and type `/handoff` at a task boundary.

## The result in one table

**Real use** — one real 30-request working session replayed in one conversation, same start commit, Opus main both ways:

| | Opus, no plugin | Opus + plugin, one session | Opus + plugin, fresh session at the 2 task boundaries |
|---|---|---|---|
| Cost | $18.62 | $14.72 (×0.79) | **$12.46 (×0.67)** |
| Time | 33 min | 29 min | 31 min (incl. writing notes) |
| Result | 4+1 commits, tests pass | same features, tests pass | same features, tests pass |

In-session rules (narrow reads, RTK, short answers, lead gate) saved 21%; handing off to a fresh session at task boundaries saved another 15%, since each new session starts from a short note instead of re-reading the whole history.

**Controlled** — 
30 paired runs per size against **Opus 5.5 solo** on the same task, graded by hidden tests, official list prices, 1-hour cache everywhere ([full write-up](docs/experiments/2026-11-30-sonnet-direct.md)).

| Who does the work | Cost vs Opus solo | Time | Quality |
|---|---|---|---|
| **Sonnet main session, directly** (cheapest; optional) | **×0.38–0.63** | ×0.58–0.78 | equal (1–7 modules all passed) |
| Sonnet main → Sonnet lead | ×0.60–0.80 | shorter | lost an edge case on the hardest task (17/30) |
| Sonnet main → Opus lead | ×1.38–1.52 on harder implementation | longer | equal |
| Opus main + all rules, directly (1 large run) | ×0.77 of plain Opus | equal | equal |

**Why:** every subagent you start writes its own system prompt, rules and tools to the cache and re-reads the code — a fixed cost each time that ate most of the saving from a cheaper model. And details get lost in the hand-off: the Sonnet *lead* missed a "null for empty input" case 13 times in 30; the same Sonnet working directly never did.

## How we measured

1. **Controlled, crossed runs.** Seven task cells — implementation of 1 / 3 / 5 modules, a 7-turn session, read-only investigation L / M / H — each run **30 times per condition**. Every candidate is paired with an Opus 5.5 solo run of the same rep, and the run order of conditions inside a rep is shuffled, so time-of-day, cache state and rate limits hit both sides alike. Quality is graded by hidden tests (implementation) or an answer key (investigation); cost is tokens × official prices including subagents, with a 1-hour cache everywhere. Statistics are paired: mean difference and geometric-mean cost ratio with bootstrap 95% CIs, sign test, effect size. Screening came first (1 run per cell, ~15 structures; any candidate more expensive than solo even once was dropped), then one-at-a-time rule changes, then the 30-run final.
2. **Real-project replay, crossed.** One real working day's session (30 requests across a web and a mobile repo, design links, screenshots) replayed request by request in a single conversation, from the same start commits, with and without the plugin **side by side at the same time** on the same model (Opus). Clones carried no refs past the start commit; push, emulator and installs were denied in both arms. Compared: cost, time, tokens, commits, typecheck and tests.

## What the plugin does (v0.3.5)

1. **The main session works, on your model.** Implementation, investigation and fixes of any size are done directly. The plugin does not pin a model; a Sonnet main session is the cheapest option we measured.
2. **A bigger model only when needed** (when your main session runs a smaller model such as Sonnet). After the same fix fails twice → an Opus lead with only the failure context. If the user asks → an Opus session from the start. If the request is ambiguous or design-heavy → the main session suggests Opus in one line and the user decides. Never switch models mid-session (`/model` breaks the cache).
3. **Leads need a reason.** A lead is started only with a `리드 사유:` (*lead reason*) line — parallel work the user approved, a long job (30 min+) where the main context must be protected, the user's request, or Opus after a failure. `scripts/lead-gate.sh` (PreToolUse hook, shipped in `hooks/hooks.json`) denies lead calls without it. When a lead runs, it works alone and splits into tiered worker briefs only when the delegation conditions hold.
4. **Session rules.** One task per session. At a task boundary with a large context, write a handoff note and continue in a fresh session. **Idle over an hour → fresh session**: the cache has expired, so continuing re-writes the whole context (~40× a cache read). `scripts/idle-cache-guard.sh` (UserPromptSubmit hook) blocks the first prompt once in that case (resend to continue) and stays quiet while a background task of the session is still running or a hold file is set.
5. **Keep tool results small.** They are re-read on every later turn: read ranges not whole files, send long output to a file, keep an output-compressing hook such as RTK (turning it off cost +24–53%). Short answers come second.
6. **Handoff note** at a task boundary, in 7 parts: objective, established facts, applied changes, verification, dead ends, remaining plan, environment. Existing notes are appended to, never overwritten, and checked (preservation, format, facts, unverified marks) before continuing.

### Agents
| Role | Agent | Model | When |
|---|---|---|---|
| Main | your session | your choice | always — talks and does the work |
| Lead | `handoff-lead` | same as main (`inherit`); bigger model after a failure | only with a stated reason |
| Workers | `handoff-worker-opus` / `handoff-worker` / `handoff-worker-haiku` | Opus / Sonnet / Haiku | only when a lead delegates |
| Reviewer | `handoff-reviewer` | Opus 5.5 | before a high-risk merge or push |
| Helper / Runner | `handoff-helper` / `handoff-runner` | Haiku 5.5 | chores / fixed repeated commands |

All agents carry a `tools:` allowlist (no MCP or browser tools), which cut a subagent's first turn from ~55K to ~11K tokens in our logs.

### Scripts
- `session_tokens.py <session id> --json` — tokens and cost of a session, subagents included.
- `compare_sessions.py` — compare your own sessions (context growth, cost per request).
- `session_cache_state.py <transcript>` — idle seconds and context size (used by the idle guard and a status line).

## What was tried and dropped
Measured against Opus solo and dropped because they cost more at least once or lost quality: a fixed Opus lead, an Explore scout in front of a lead, a lead hiring its own workers, plan-then-split, fork subagents, effort low with a high retry, `omitClaudeMd`, a helper for investigation, and turning RTK off.

## Limits
- One codebase and one kind of task: spec-clear modules and read-only questions. **Not measured:** ambiguous or design-heavy requests, UI work, changes spanning two repositories — this is where Sonnet may fall short, hence rule 2.
- The large-request comparison is one run per condition.
- Prices are list-price estimates; subscription usage may differ.

## Evidence from papers
| Claim | Source |
|---|---|
| Frequent structured compaction keeps accuracy near baseline on long tasks (Opus 4.5: −3.7 to +5.6 pp) | Belcak et al., "You don't need long context" (NVIDIA), §3 |
| A good compaction is a handoff brief, not a recap | same, App. A / G.1 |
| Most long-input savings come from selective reading (grep → read a range) | same, §4 |
| Under flat pricing, compaction cost more than baseline in 28 of 44 long-horizon configs — so compact at task boundaries only (our reading of the tables) | same, App. C (our count) |
| Turning repeated work into scripts cuts tokens 79–90% on reruns | GenericAgent §4.4 |

## History
- **v0.3.5** (2026-11-30): main session works directly; Opus and leads only with a reason; lead gate and idle guard hooks; session rules. Basis above.
- **v0.3.3** (2026-11-24): one 12-module Swift task, 332 hidden tests, 3 runs each — Sonnet main + Opus lead alone $11.7, delegated tiers $12.6, Opus solo $13.7, Fable lead + Opus workers $19.1 ([write-up](docs/experiments/2026-11-22-worker-tiers.md)).
- **v0.3.1–0.3.2**: tool allowlists, 3-line hand-backs, continuing one agent by SendMessage instead of respawning.
- **49-session log study**: a session that does the work itself grows 50–80K tokens every 50 calls; ~80% of it is command output, screenshots and lookups.

## Feedback
Please try it and open an [issue](https://github.com/lumpen-mya/claude-handoff/issues): where Sonnet fell short, token/time before and after, rules that felt wrong.

---

## 한국어

**쓰던 모델 그대로, 품질은 같게, 작업당 비용은 줄이기.** 실측으로 만든 Claude Code 플러그인입니다. 메인 세션이 직접 일하고, 서브에이전트 리드는 이유가 있을 때만 씁니다. 상태는 인수인계 md 노트로 넘겨 작업 경계에서 새 세션으로 이어갑니다.

**설치 (터미널 한 줄)**
```
claude plugin marketplace add lumpen-mya/claude-handoff && claude plugin install handoff@claude-handoff
```
모델은 쓰던 것을 그대로 씁니다. 필요하면 `examples/settings.json`(캐시 1시간)을 `~/.claude/settings.json`에 넣고, 작업 경계에서 `/handoff`를 입력합니다.

**실사용 재생** (실제 작업 세션의 요청 30개를 같은 시작 커밋에서 한 대화로 재생, 둘 다 Opus 메인): 플러그인 없이 $18.62·33분, 플러그인 적용(한 세션) $14.72(×0.79)·29분, 플러그인 적용 + 작업 경계 2곳에서 인수인계 노트로 새 세션 $12.46(×0.67)·31분. 결과 기능·테스트 통과는 셋 다 같음. 세션 안 규칙으로 21%, 경계에서 세션을 나눠 15% 더 줄었습니다.

**실측 결과** (같은 과제를 Opus 5.5 단독과 크기별 30쌍 비교, 숨긴 테스트 채점, 공식 단가, 캐시 1시간, [상세](docs/experiments/2026-11-30-sonnet-direct.md))

| 누가 일하나 | Opus 단독 대비 비용 | 시간 | 품질 |
|---|---|---|---|
| **Sonnet 메인이 직접** (가장 쌈, 선택) | **×0.38~0.63** | ×0.58~0.78 | 같음 (모듈 1~7개 전부 통과) |
| Sonnet 메인 → Sonnet 리드 | ×0.60~0.80 | 짧음 | 가장 어려운 과제에서 경계 조건 누락 (17/30) |
| Sonnet 메인 → Opus 리드 | 어려운 구현에서 ×1.38~1.52 | 김 | 같음 |
| Opus 메인 + 규칙 전부, 직접 (큰 과제 1회) | 순수 Opus의 ×0.77 | 같음 | 같음 |

서브에이전트를 띄울 때마다 시스템 프롬프트·규칙·도구를 캐시에 새로 쓰고 코드를 다시 읽는 고정 비용이 들어, 싼 모델로 아낀 몫을 대부분 먹었습니다. 넘기는 과정에서 세부도 빠졌습니다. Sonnet *리드*는 "빈 입력이면 null" 조건을 30번 중 13번 놓쳤고, 같은 Sonnet이 직접 할 때는 한 번도 놓치지 않았습니다.

**어떻게 쟀나**
1. **크기별 30회 교차 실행.** 구현 모듈 1·3·5개, 7턴 긴 세션, 읽기 전용 조사 L·M·H의 7칸을 조건마다 **30회씩** 돌렸습니다. 후보마다 같은 회차의 Opus 5.5 단독 실행과 쌍을 이루고, 한 회차 안의 조건 순서를 무작위로 섞어 시간대·캐시 상태·사용량 제한이 양쪽에 똑같이 걸리게 했습니다. 품질은 숨긴 테스트(구현)와 정답지(조사)로 채점, 비용은 서브에이전트 포함 토큰×공식 단가, 캐시는 모두 1시간. 통계는 쌍 비교(평균 차이·기하평균 비용 비율의 부트스트랩 95% 신뢰구간, 부호 검정, 효과 크기)입니다. 먼저 구조 약 15개를 칸마다 1회씩 걸러(한 번이라도 단독보다 비싸면 탈락), 규칙을 하나씩 조정한 뒤 30회 본실험을 했습니다.
2. **실제 프로젝트 복기 교차 실행.** 실제 하루 작업 세션(web·모바일 두 레포, 디자인 링크·스크린샷 포함 요청 30개)을 같은 시작 커밋에서 한 대화로 요청마다 재생하고, 같은 모델(Opus)로 플러그인 적용·미적용을 **동시에 나란히** 돌렸습니다. 클론에는 시작 이후 커밋을 남기지 않았고 push·에뮬레이터·설치는 양쪽 다 막았습니다. 비용·시간·토큰·커밋·타입체크·테스트를 비교했습니다.

**동작 (v0.3.5)**
1. **쓰던 모델의 메인이 직접 일합니다.** 구현·조사·수정은 크기와 상관없이 메인이 합니다. 모델은 고정하지 않으며, 잰 것 중 가장 싼 건 Sonnet 메인입니다.
2. **더 큰 모델은 필요할 때만**(메인이 Sonnet처럼 작은 모델일 때). 같은 수정이 2번 실패하면 실패 내용만 담아 Opus 리드에게, 사용자가 요청하면 처음부터 Opus 세션으로, 요구가 모호하거나 설계 판단이 크면 메인이 한 줄 제안하고 사용자가 정합니다. 세션 중 `/model` 전환은 캐시가 깨지므로 하지 않습니다.
3. **리드는 사유가 있을 때만.** `리드 사유:` 줄(사용자가 승인한 병렬, 30분 넘는 작업, 사용자 요청, 실패 후 Opus)이 없으면 `lead-gate.sh` 훅이 리드 호출을 막습니다. 리드는 기본 혼자 일하고 위임 조건이 맞을 때만 등급별 워커에게 나눕니다.
4. **세션 규칙.** 작업 하나는 한 세션에서. 작업 경계에서 맥락이 크면 인수인계 노트를 쓰고 새 세션으로. **1시간 넘게 쉬면 새 세션**: 캐시가 만료돼 이어가면 맥락 전체를 다시 씁니다(캐시 읽기의 약 40배). `idle-cache-guard.sh` 훅이 이때 첫 메시지를 한 번 막고 알립니다(다시 보내면 진행). 세션의 백그라운드 작업이 돌고 있거나 hold 파일이 있으면 막지 않습니다.
5. **도구 결과를 작게.** 이후 매 턴 다시 읽히므로 파일은 필요한 구간만, 긴 출력은 파일로 보내고, RTK 같은 출력 압축 훅을 유지합니다(끄면 24~53% 비쌈). 답변 짧게는 그다음입니다.
6. **인수인계 노트 7항목**: 목표, 확인된 사실, 적용한 변경, 검증, 막다른 길, 남은 계획, 환경. 기존 노트는 덮어쓰지 않고 덧붙이며, 이어가기 전에 보존·형식·사실·미확인 표시를 점검합니다.

**실험에서 뺀 것** (Opus 단독보다 한 번이라도 비싸거나 품질이 떨어짐): Opus 리드 고정, 리드 앞 Explore 스카우트, 리드가 워커 직접 고용, 계획 후 분할, fork 서브에이전트, effort low + 실패 시 high, `omitClaudeMd`, 조사용 helper, RTK 끄기.

**한계**: 코드베이스 하나, 스펙이 분명한 모듈과 읽기 전용 질문만 쟀습니다. 모호하거나 설계가 큰 요청, UI 작업, 두 저장소에 걸친 변경은 재지 않았고, Sonnet이 부족할 수 있는 곳이라 2번 규칙을 둡니다. 큰 과제 비교는 조건마다 1회입니다. 비용은 공식 단가 추정이라 구독 사용량과 다를 수 있습니다.

후기는 [Issues](https://github.com/lumpen-mya/claude-handoff/issues)에 남겨 주세요. Sonnet이 부족했던 작업, 쓰기 전후의 토큰·시간, 어색한 규칙이 특히 도움이 됩니다.

## License
MIT
