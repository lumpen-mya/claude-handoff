# save-my-tokens

> Formerly the `handoff` plugin. The repo keeps its name (`claude-handoff`) so existing links still work.

**Up to 51% fewer tokens for your coding agent, with about as many tasks solved** (measured in Claude Code). A free plugin for **Claude Code, Codex, Cursor, Grok Build and Antigravity**, built on methods from several papers and [Microsoft's TokenEconomizer](https://github.com/microsoft/TokenEconomizer).

[한국어](#한국어) · [Page in Korean, with pictures](https://tokens.lumpen.fyi) · ![version](https://img.shields.io/badge/version-0.7.6-4f46e5) ![license](https://img.shields.io/badge/license-MIT-blue)

## How much it saves

| Agent | Saved | Measured on | Solved, without → with |
|---|---|---|---|
| **Claude Code** | **−51% tokens, −32% cost** | 70 short tasks, SWE-Bench | 55 → 55 |
| | **−34% tokens, −20% cost** | 160 requests in long sessions, Web-Bench | 131 → 125 |
| **Antigravity** | **−63% input tokens** (−20% without the largest task) | 4 small tasks, twice each | all |
| **Cursor** | **−11% estimated cost** (+5% on the shortest task) | 4 small tasks, 2 to 4 runs each | all |
| **Codex** | one 6,000-line test log: 41,022 → 3,907 characters | whole tasks not measured yet | – |
| **Grok Build** | the same log: about 22,000 → 1,100 characters | whole tasks not measured yet | – |

Same tasks, same model, with and without the plugin; Claude Code numbers are from public benchmarks. [How it was tested](#how-it-was-tested)

## Install

**Claude Code**
```
claude plugin marketplace add lumpen-mya/claude-handoff && claude plugin install save-my-tokens@claude-handoff
```
**Codex** (then open `/hooks` in Codex and trust the plugin's hooks; without that they do not run)
```
codex plugin marketplace add lumpen-mya/claude-handoff && codex plugin add save-my-tokens@claude-handoff
```
**Cursor**
```
git clone https://github.com/lumpen-mya/claude-handoff && mkdir -p ~/.cursor/plugins/local && cp -r claude-handoff/plugins/save-my-tokens ~/.cursor/plugins/local/
```
**Grok Build** (already there if you have it in Claude Code; `--trust` accepts its hooks)
```
grok plugin marketplace add lumpen-mya/claude-handoff && grok plugin install save-my-tokens --trust
```
**Antigravity**
```
agy plugin install https://github.com/lumpen-mya/claude-handoff/tree/main/plugins/save-my-tokens
```
It works from the next session on; there is nothing to set up. It needs `bash`, `python3` and `jq`.

## How it saves

| | What it does | Method from | Claude Code | Codex | Cursor | Grok Build | Antigravity |
|---|---|---|---|---|---|---|---|
| **Unused tools left out** | Their descriptions are not sent with every request; one comes back when it is needed | Microsoft TokenEconomizer | ✓ | by hand | – | by hand | by hand |
| **Long output folded** | Start, end and error lines stay, the full text goes to a file | [GenericAgent](https://arxiv.org/abs/2604.17091) | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Handoff note** | A long conversation goes on in a new one with a short note | [NVIDIA](https://arxiv.org/abs/2611.05306), [Handoff Debt](https://arxiv.org/abs/2606.02875) | ✓ | ✓ | ✓ | ✓ | ✓ |
| **Notice at 150K tokens** | Says when to compact or move on | | ✓ | ✓ | – | ✓ | ✓ |
| **Earlier compaction** | At about 167K tokens instead of 365K: −33% cost past 130K tokens | | ✓ | – | – | – | – |
| **Short-output rule** | Reads and prints only what is needed, keeps answers short | | ✓ | – | ✓ | – | ✓ |

Per agent: [Codex](https://github.com/lumpen-mya/claude-handoff/blob/main/codex/README.md) · [Cursor](https://github.com/lumpen-mya/claude-handoff/blob/main/cursor/README.md) · [Grok Build](https://github.com/lumpen-mya/claude-handoff/blob/main/grok/README.md) · [Antigravity](https://github.com/lumpen-mya/claude-handoff/blob/main/antigravity/README.md)

## How it was tested

- **Same tasks, same model, with and without the plugin.** Claude Code: public benchmarks (SWE-Bench, Web-Bench) with Claude Sonnet 5.5, graded by their own tests.
- **95% confidence intervals, tokens:** 45 to 58% on the short tasks, 30 to 38% on the long ones.
- **All rows and scripts are public:** [benchmarks](https://github.com/lumpen-mya/claude-handoff/tree/main/benchmarks) · [latest results](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-31-v0.7.6.md), including the runs that went badly.
- **Limits:** in Claude Code, one run per task and one model. The short tasks ran without the short-output rule. Of the 6 long requests fewer, one project that went wrong early accounts for all; in 8 repeats each it failed as often without the rule. Cursor and Antigravity: few, small tasks.

## Turn it off

- Ask your agent: "turn off save-my-tokens and put my settings back". In Claude Code do this before you uninstall: left-out tools and the compaction setting stay otherwise.
- Everything runs on your computer. The only network call is the GitHub star, and only if you approve it.

[All details, rules and switches](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.md) · [Report a problem](https://github.com/lumpen-mya/claude-handoff/issues)

---
## 한국어

**코딩 에이전트의 토큰을 최대 51% 줄이고, 푸는 문제 수는 거의 그대로입니다**(Claude Code에서 잰 값). **Claude Code, Codex, Cursor, Grok Build, Antigravity**에서 쓰는 무료 플러그인이고, 여러 논문과 [Microsoft TokenEconomizer](https://github.com/microsoft/TokenEconomizer)의 방식을 가져와 만들었습니다. 소개 페이지: [tokens.lumpen.fyi](https://tokens.lumpen.fyi)

**얼마나 줄어드나**

| 에이전트 | 절약 | 잰 작업 | 푼 문제 (없음 → 켬) |
|---|---|---|---|
| **Claude Code** | **토큰 −51%, 비용 −32%** | 짧은 작업 70개, SWE-Bench | 55 → 55 |
| | **토큰 −34%, 비용 −20%** | 긴 세션의 요청 160개, Web-Bench | 131 → 125 |
| **Antigravity** | **입력 토큰 −63%** (가장 큰 작업을 빼면 −20%) | 작은 작업 4개, 2번씩 | 모두 |
| **Cursor** | **추정 비용 −11%** (가장 짧은 작업은 +5%) | 작은 작업 4개, 2~4번씩 | 모두 |
| **Codex** | 6,000줄 테스트 로그 하나: 41,022 → 3,907자 | 작업 전체는 아직 재지 않음 | – |
| **Grok Build** | 같은 로그: 약 22,000 → 1,100자 | 작업 전체는 아직 재지 않음 | – |

**설치**: 위 [Install](#install)에서 쓰는 에이전트의 명령을 터미널에 붙여넣으면 됩니다. 다음 세션부터 적용되고 따로 설정할 것은 없습니다. Codex는 설치한 뒤 `/hooks`를 열어 이 플러그인의 훅을 신뢰해야 작동합니다. `bash`, `python3`, `jq`가 필요합니다.

**어떻게 줄이나**

| | 하는 일 | 가져온 곳 | 되는 에이전트 |
|---|---|---|---|
| **안 쓰는 도구 빼기** | 도구 설명을 요청마다 보내지 않고, 필요하면 되살립니다 | Microsoft TokenEconomizer | Claude Code (Codex·Grok Build·Antigravity는 직접 설정) |
| **긴 출력 접기** | 앞뒤와 오류 줄만 남기고 전체는 파일로 저장합니다 | [GenericAgent](https://arxiv.org/abs/2604.17091) 논문 | 모두 |
| **인수인계 노트** | 긴 대화를 짧은 노트로 새 대화에 옮깁니다 | [NVIDIA](https://arxiv.org/abs/2611.05306)·[Handoff Debt](https://arxiv.org/abs/2606.02875) 논문 | 모두 |
| **15만 토큰 알림** | 압축하거나 옮길 때를 알려 줍니다 | | Cursor 빼고 모두 |
| **빠른 자동 압축** | 약 36만 5천 대신 약 16만 7천 토큰에서 압축합니다. 13만 토큰을 넘은 뒤의 비용이 33% 줄었습니다 | | Claude Code |
| **짧은 출력 규칙** | 필요한 만큼만 읽고 출력하고, 답을 짧게 합니다 | | Claude Code, Cursor, Antigravity |

**어떻게 쟀나**
- **같은 문제를 같은 모델로, 플러그인을 끄고 풀 때와 켜고 풀 때**를 비교했습니다. Claude Code는 공개 벤치마크(SWE-Bench, Web-Bench)를 Claude Sonnet 5.5로 풀고, 벤치마크의 테스트로 채점했습니다.
- **토큰의 95% 신뢰구간**은 짧은 작업 45~58%, 긴 작업 30~38%입니다.
- **모든 기록과 스크립트를 공개합니다**: [benchmarks](https://github.com/lumpen-mya/claude-handoff/tree/main/benchmarks) · [최신 결과](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-31-v0.7.6.md). 결과가 나빴던 회차도 들어 있습니다.
- **한계**: Claude Code는 과제마다 1회, 모델 하나로 쟀습니다. 짧은 작업은 짧은 출력 규칙 없이 쟀습니다. 긴 작업에서 덜 푼 6개는 초반에 틀린 한 프로젝트 때문이고, 8번씩 다시 해 보니 규칙이 없을 때도 똑같이 틀렸습니다. Cursor와 Antigravity는 작은 작업 몇 개로만 쟀습니다.

**끄기**: 에이전트에게 「save-my-tokens 끄고 설정을 원래대로 돌려 줘」라고 하세요. Claude Code에서는 지우기 전에 꼭 먼저 하세요. 그냥 지우면 빼 둔 도구와 압축 설정이 남습니다. 모두 내 컴퓨터에서만 돌고, 별 누르기를 승인했을 때만 GitHub에 연결합니다.

[자세한 설명과 모든 설정](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.ko.md) · [문제 알리기](https://github.com/lumpen-mya/claude-handoff/issues)

## License
MIT
