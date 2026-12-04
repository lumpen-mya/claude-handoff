# save-my-tokens

> Formerly the `handoff` plugin. The repo keeps its name (`claude-handoff`) so existing links still work.

**Same results, lower cost — on whatever model you use.** A Claude Code plugin: the main session does the work itself, subagent leads only with a reason, and a handoff note to a fresh session at every task boundary.

![license](https://img.shields.io/badge/license-MIT-blue) ![status](https://img.shields.io/badge/status-experimental%20v0.4.1-orange) ![claude code](https://img.shields.io/badge/Claude%20Code-plugin-8A2BE2)

```
claude plugin marketplace add lumpen-mya/claude-handoff && claude plugin install save-my-tokens@claude-handoff
```

## Results

**Real work** — one real 30-request session replayed 15 times, same start commit, Opus main in all arms:

| | All work done | Cost (completed runs) | Time |
|---|---|---|---|
| No plugin | 13/15 | $19.85 | 35 min |
| **With the plugin** | **15/15** | **$13.85 — ×0.68 (95% CI 0.59–0.78), cheaper in 13/13** | 34 min |

Runs that skipped a request (they asked a scoping question instead of implementing one cross-repo change) are excluded from the cost comparison. All runs passed typecheck and tests.

**Controlled** — 7 task sizes × 30 paired runs vs Opus 5.5 solo, hidden-test graded:

| Who does the work | Cost vs Opus solo | Quality |
|---|---|---|
| Sonnet main, directly | ×0.38–0.63 | equal |
| Sonnet main → Sonnet lead | ×0.60–0.80 | lost an edge case (17/30 on the hardest) |
| Sonnet main → Opus lead | ×1.38–1.52 | equal |

Tested in Claude Code on front-end work only.

## Rules
1. The main session does the work itself, on your model. A smaller model goes up to a bigger one only after the same fix fails twice or on request.
2. A subagent lead only with a reason (`리드 사유:` — parallel, long job, user request, bigger model after failure); enforced by a hook.
3. At every task boundary (work committed, or moving on), write a handoff note and continue in a fresh session.
4. Idle over an hour → fresh session (the cache has expired); a hook warns once.
5. Keep tool results small: read ranges, send long output to a file, and the plugin's built-in Bash hook folds long output to head, tail and error lines with the full log path (RTK-style, no extra binary; every permission mode, measured −71% on one project).
6. Decide where each task runs: here (quick things, the follow-up to what you just found), a subagent (a piece you need back now), or its own session (a self-contained task; parallel only when files do not overlap). A new session is always fresh — no shared context — and gets a brief in a fixed 8-part form (task, where, done when, decisions, known and tried, do not touch, read first, report result first). The user picks for tasks they name; nothing you propose starts without their OK.

Codex: the rules and note format can be copied; agents and hooks are Claude Code only — see [codex/](codex/README.md).

## Subagent guards and option modes (v0.3.9)
Hooks that make subagent limits real instead of instructions (`agent_type` and `agent_id` verified present in the hook input with `claude -p`, 2026-12-04):
- **scope-guard** (PreToolUse): per-agent read line ranges, read-deny folders, write allowlist, optional Bash deny, and a denial cap (default 2, then "stop and report"). Policy files live in `~/.claude/handoffs/scope/<agent_type>.json`; no file means no limits.
- **format-guard** (SubagentStop): force a subagent's final message to JSON or a unified diff, at most 2 retries (opt-in via `scope/format.json`).
- **maxTurns** in every agent except the lead; `scope-clear.py` removes the per-task policies.

Two opt-in modes, used only when you ask (default stays the single-model main):
- **Option A** — Opus lead decides locations and ranges, Sonnet workers stay inside them (read sharing: the main passes what it already read).
- **Option B** — horizontal collaboration, default 3 role agents (you can set the number) writing only their own board section.

First measurement, one small bug-fix task (3 source files), one run each, Opus 5.5 main: no skill **$0.47** · skill **$0.58** · option A **$0.79–0.86** · option B **$1.05–1.17**. Cost followed the number of agents; read sharing helped option A slightly (−8%, within noise) and hurt option B (+11%) on a task this small. See [docs/experiments/2026-12-04-structure-cost.md](docs/experiments/2026-12-04-structure-cost.md).

## Model tiers
The rules speak in tiers, never versions — agents use tier aliases, so they always run the latest model of that tier. The plugin targets Claude Code; on other tools apply the same tier.

| Tier | Claude Code | Codex (OpenAI) | Gemini CLI | Grok |
|---|---|---|---|---|
| Large — hard work, review, after two failed fixes | Opus | Astra | Pro | flagship Grok |
| Mid — everyday implementation | Sonnet | Sol | Flash | lower-cost Grok |
| Small — fixed commands, chores | Haiku | Luna | Flash-Lite | lower-cost Grok |

## Papers referenced
- Belcak et al., "You don't need long context" (NVIDIA) — [arXiv:2611.05306](https://arxiv.org/abs/2611.05306)
- "Handoff Debt" — [arXiv:2606.02875](https://arxiv.org/abs/2606.02875)
- Paritok (tool-schema filtering) — [arXiv:2609.22114](https://arxiv.org/abs/2609.22114)
- Bai et al. (run-to-run cost variance of coding agents) — [arXiv:2604.22750](https://arxiv.org/abs/2604.22750)
- Task decomposition in multi-agent systems — [arXiv:2512.08296](https://arxiv.org/abs/2512.08296)
- GenericAgent (SOP/script reuse)
- Anthropic docs: prompt caching, Claude Code costs and subagents

Details: [docs/experiments/2026-11-30-sonnet-direct.md](docs/experiments/2026-11-30-sonnet-direct.md) · Feedback: [Issues](https://github.com/lumpen-mya/claude-handoff/issues)

---

## 한국어

**결과는 같게, 비용은 낮게 — 쓰던 모델 그대로.** 메인 세션이 직접 일하고, 서브에이전트 리드는 이유가 있을 때만 쓰며, 작업 경계마다 인수인계 노트로 새 세션을 엽니다.

**실제 작업** (실제 세션의 요청 30개를 15회 재생, 같은 시작 커밋, 모두 Opus 메인)

| | 작업 전부 완료 | 비용 (완료한 회차) | 시간 |
|---|---|---|---|
| 플러그인 없음 | 13/15 | $19.85 | 35분 |
| **플러그인 적용** | **15/15** | **$13.85 — ×0.68 (95% 신뢰구간 0.59~0.78), 13회 모두 더 쌈** | 34분 |

요청 하나를 구현하지 않고 넘어간 회차(두 레포에 걸친 변경에서 범위만 되묻고 멈춤)는 비용 비교에서 뺐습니다. 타입체크·테스트는 모든 회차가 통과했습니다.

**통제 실험** (작업 크기 7가지 × 30쌍, Opus 5.5 단독 대비, 숨긴 테스트 채점): Sonnet 메인 직접 ×0.38~0.63·품질 같음, Sonnet 메인→Sonnet 리드 ×0.60~0.80·경계 조건 누락, Sonnet 메인→Opus 리드 ×1.38~1.52.

Claude Code에서 프론트엔드 작업으로만 테스트했습니다.

**규칙**
1. 메인이 쓰던 모델로 직접 일합니다. 작은 모델은 같은 수정이 2번 실패하거나 요청이 있을 때만 큰 모델로 올립니다.
2. 리드는 사유가 있을 때만(`리드 사유:`), 훅이 강제합니다.
3. 작업 경계마다(커밋했거나 다른 작업으로 넘어갈 때) 인수인계 노트를 쓰고 새 세션으로 넘어갑니다.
4. 1시간 넘게 쉬면 새 세션(캐시 만료). 훅이 한 번 알립니다.
5. 도구 결과를 작게: 필요한 구간만 읽고, 긴 출력은 파일로. 플러그인에 든 Bash 훅이 긴 출력을 앞·뒤·오류 줄과 전체 로그 경로로 접습니다(RTK와 같은 일, 별도 설치 없음. 모든 권한 모드, 한 프로젝트 실측 −71%).
6. 일마다 어디서 할지 정합니다: 여기(빠른 일, 방금 찾은 것의 후속), 서브에이전트(지금 결과가 필요한 일부), 새 세션(그 자체로 끝나는 일, 파일이 겹치지 않을 때만 병렬). 새 세션은 언제나 맥락을 공유하지 않고 시작하며, 지시문은 정해진 8칸 양식(할 일·위치·완료 기준·결정·알아낸 것·건드리지 말 것·먼저 읽을 것·결과 먼저 보고)으로 씁니다. 사용자가 시킨 일은 사용자가 고르고, 제가 제안한 일은 허락 전엔 시작하지 않습니다.

**서브에이전트 가드와 옵션 모드 (v0.3.9)** — 지시였던 제한을 훅으로 강제합니다(훅 입력에 `agent_type`·`agent_id`가 들어오는 것을 `claude -p`로 확인). scope-guard(에이전트별 읽기 줄 범위·읽기 금지·쓰기 허용·Bash 금지·거부 2회 상한), format-guard(최종 출력 JSON·diff 강제, 선택), 리드 외 에이전트의 `maxTurns`. 옵션 A(Opus 리드가 범위를 정하고 Sonnet 워커)와 옵션 B(역할 에이전트 3명 기본, 인원 지정 가능 수평 협업)는 요청할 때만 씁니다. 작은 작업 1회 측정: 노스킬 $0.47, 스킬 $0.58, 옵션 A $0.79~0.86, 옵션 B $1.05~1.17 — 에이전트 수에 따라 비용이 늘었습니다. 자세한 내용은 [docs/experiments/2026-12-04-structure-cost.md](docs/experiments/2026-12-04-structure-cost.md).

**모델 등급** — 규칙은 버전이 아니라 등급으로 적고, 에이전트는 등급 별칭을 써서 항상 그 등급의 최신 모델로 돕니다. 플러그인은 Claude Code용이며, 다른 도구에서는 같은 등급을 쓰면 됩니다.

| 등급 | Claude Code | Codex (OpenAI) | Gemini CLI | Grok |
|---|---|---|---|---|
| 큰 모델 — 어려운 작업, 검토, 2번 실패 후 | Opus | Astra | Pro | 최상위 Grok |
| 중간 — 일상 구현 | Sonnet | Sol | Flash | 저가형 Grok |
| 작은 모델 — 고정 명령, 잡일 | Haiku | Luna | Flash-Lite | 저가형 Grok |

참고 논문은 위 "Papers referenced"와 같습니다.

## License
MIT
