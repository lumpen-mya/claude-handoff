# save-my-tokens

**Up to 51% fewer tokens for your coding agent, with about as many tasks solved** (measured in Claude Code). A free plugin for **Claude Code, Codex, Cursor, Grok Build and Antigravity**, built on methods from several papers and [Microsoft's TokenEconomizer](https://github.com/microsoft/TokenEconomizer).

[한국어](#한국어) · [Website](https://tokens.lumpen.fyi) · ![version](https://img.shields.io/badge/version-0.7.6-4f46e5) ![license](https://img.shields.io/badge/license-MIT-blue)

## Savings

| Agent | Saved | Measured on |
|---|---|---|
| **Claude Code** | **−51% tokens, −32% cost** | 70 short tasks (SWE-Bench), solved 55 → 55 |
| | **−34% tokens, −20% cost** | 160 requests in long sessions (Web-Bench), solved 131 → 125 |
| **Antigravity** | **−63% input tokens** (−20% without the largest task) | 4 small tasks |
| **Cursor** | **−11% estimated cost** (+5% on the shortest) | 4 small tasks |
| **Codex, Grok Build** | a long log shrinks to under a tenth | whole tasks not measured yet |

Same tasks and model, with and without the plugin. Claude Code: Sonnet 5.5, one run per task, 95% intervals 45–58% (short) and 30–38% (long). [Results](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-31-v0.7.6.md) · [Scripts and raw data](https://github.com/lumpen-mya/claude-handoff/tree/main/benchmarks)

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
Works from the next session. Needs `bash`, `python3` and `jq`.

## How it saves

- **Leaves out unused tools** (Claude Code) and brings one back when needed.
- **Keeps only the important parts of long output**; the full text stays in a file.
- **Hands over long conversations** with a short note, and compacts earlier in Claude Code.

## Turn it off

Ask your agent: "turn off save-my-tokens and put my settings back". In Claude Code do this **before you uninstall**, or left-out tools and the compaction setting stay.

[All details](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.md) · [Codex](https://github.com/lumpen-mya/claude-handoff/blob/main/codex/README.md) · [Cursor](https://github.com/lumpen-mya/claude-handoff/blob/main/cursor/README.md) · [Grok Build](https://github.com/lumpen-mya/claude-handoff/blob/main/grok/README.md) · [Antigravity](https://github.com/lumpen-mya/claude-handoff/blob/main/antigravity/README.md) · [Issues](https://github.com/lumpen-mya/claude-handoff/issues)

---
## 한국어

**코딩 에이전트의 토큰을 최대 51% 줄이고, 푸는 문제 수는 거의 그대로입니다**(Claude Code에서 잰 값). **Claude Code, Codex, Cursor, Grok Build, Antigravity**에서 쓰는 무료 플러그인이고, 여러 논문과 [Microsoft TokenEconomizer](https://github.com/microsoft/TokenEconomizer)의 방식을 가져와 만들었습니다.

| 에이전트 | 절약 | 잰 작업 |
|---|---|---|
| **Claude Code** | **토큰 −51%, 비용 −32%** | 짧은 작업 70개(SWE-Bench), 푼 문제 55 → 55 |
| | **토큰 −34%, 비용 −20%** | 긴 세션의 요청 160개(Web-Bench), 푼 문제 131 → 125 |
| **Antigravity** | **입력 토큰 −63%** (가장 큰 작업을 빼면 −20%) | 작은 작업 4개 |
| **Cursor** | **추정 비용 −11%** (가장 짧은 작업은 +5%) | 작은 작업 4개 |
| **Codex, Grok Build** | 긴 로그가 10분의 1 이하로 줄어듦 | 작업 전체는 아직 재지 않음 |

같은 문제를 같은 모델로, 플러그인을 끄고 풀 때와 켜고 풀 때를 비교했습니다. Claude Code는 Sonnet 5.5로 문제마다 한 번씩 쟀고, 95% 신뢰구간은 짧은 작업 45~58%, 긴 작업 30~38%입니다. [결과](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2026-12-31-v0.7.6.md) · [스크립트와 원자료](https://github.com/lumpen-mya/claude-handoff/tree/main/benchmarks)

**설치**: 위 [Install](#install)에서 쓰는 에이전트의 명령을 터미널에 붙여넣으세요. 다음 세션부터 적용됩니다. Codex는 `/hooks`에서 훅을 신뢰해야 작동합니다.

**줄이는 방법**
- **안 쓰는 도구는 뺍니다**(Claude Code). 필요하면 되살립니다.
- **긴 출력은 중요한 부분만 남깁니다.** 전체는 파일에 남습니다.
- **긴 대화는 짧은 노트로 넘깁니다.** Claude Code에서는 압축도 일찍 합니다.

**끄기**: 에이전트에게 「save-my-tokens 끄고 설정을 원래대로 돌려 줘」라고 하세요. Claude Code에서는 **지우기 전에** 먼저 해야 빼 둔 도구와 압축 설정이 남지 않습니다.

[자세한 설명](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.ko.md) · [문의](https://github.com/lumpen-mya/claude-handoff/issues)

## License
MIT
