# Save My Tokens

**Up to 51% fewer tokens for your coding agent, with the same performance.**

A free plugin for **Claude Code, Codex, Grok Build (formerly Cursor) and Antigravity**, built on methods from several papers and [Microsoft's TokenEconomizer](https://github.com/microsoft/TokenEconomizer).

[한국어](#한국어) · [Website](https://tokens.lumpen.fyi) · ![version](https://img.shields.io/badge/version-0.7.8-4f46e5) ![license](https://img.shields.io/badge/license-MIT-blue)

## How much it saves

**Claude Code**, the same work with and without the plugin:

| | Tokens | Cost | Solved |
|---|---|---|---|
| **Short work**: one request per conversation | **−51%** | **−32%** | 55 → 55 of 70 tasks |
| **Medium work**: 20 requests per conversation | **−31%** | **−17%** | 133.4 → 133.6 of 160 tasks |
| **Long work**: a whole project in one conversation | **−32%** | **−12%** | 851 → 851 of 851 tests |

**Other agents**

| | Saved | Measured on |
|---|---|---|
| **Antigravity** | **−63%** input tokens | 4 small tasks |
| **Grok Build** (formerly Cursor) | **−11%** estimated cost | 4 small tasks, with `cursor-agent` |
| **Codex**, and Grok Build's `grok` | a long log shrinks to under a tenth | whole tasks not measured yet |

**Compared with [TokenEconomizer](https://github.com/microsoft/TokenEconomizer)**, tokens / cost against no plugin, all three measured together in the same setup with Save My Tokens v0.7.8:

| | Short work (70 tasks) | Medium work (8 projects) | Long work (3 runs) |
|---|---|---|---|
| TokenEconomizer | −27% / −8% | −6% / +5% | −2% / −4% |
| Save My Tokens | **−38% / −22%** | **−29% / −16%** | **−35% / −8%** |
| Passed: none · TokenEconomizer · Save My Tokens | 56 · 57 · 54 of 70 | 130 · 131 · 131 of 160 | 851 each of 851 |

Within the margin of error: TokenEconomizer's medium difference and its long token difference, and the cost difference between the two plugins on long work. After a compaction, Save My Tokens forgot a formatting rule given once at the start in two of the three long runs. Measured on a different day from the table above, so the numbers differ ([record](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2027-01-02-three-arms.md)).

## Install

Paste the line for your agent into a terminal. It works from the next new session.

**Claude Code**
```
claude plugin marketplace add lumpen-mya/claude-handoff && claude plugin install save-my-tokens@claude-handoff
```
**Codex** (then open `/hooks` in Codex and trust the plugin's hooks; without that they do not run)
```
codex plugin marketplace add lumpen-mya/claude-handoff && codex plugin add save-my-tokens@claude-handoff
```
**Grok Build, app** (formerly Cursor; also `cursor-agent`). Restart the app afterwards
```
git clone https://github.com/lumpen-mya/claude-handoff && mkdir -p ~/.cursor/plugins/local && cp -r claude-handoff/plugins/save-my-tokens ~/.cursor/plugins/local/
```
**Grok Build, terminal** (`grok`; already there if you have it in Claude Code; `--trust` accepts its hooks)
```
grok plugin marketplace add lumpen-mya/claude-handoff && grok plugin install save-my-tokens --trust
```
**Antigravity**
```
agy plugin install https://github.com/lumpen-mya/claude-handoff/tree/main/plugins/save-my-tokens
```
Needs `bash`, `python3` and `jq`.

## How it saves

- **Leaves out tools you do not use** (Claude Code). Tool descriptions are sent again with every request. The ones you do not use are left out, and Claude brings one back when a task needs it. In the desktop app this includes the browser and simulator tools.
- **Keeps only the important parts of long output** (all agents). The full text stays in a file.
- **Makes long conversations smaller** (all agents). A short note carries the work into a new conversation. Claude Code also compacts earlier, which cut the cost after 130K tokens by 33%.

## How it was measured

Public benchmarks, the same model (Claude Sonnet 5.5) on both sides.

- **Short**: 70 SWE-Bench Verified tasks (sympy), once each. 95% interval for tokens: 45–58%.
- **Medium**: 8 Web-Bench projects, 54 sessions, averaged by project. 95% interval: 28–35%.
- **Long**: the Python library jinja rebuilt from empty functions in 25 requests. One run each way, so no interval.

[Results](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.md) · [Scripts and raw data](https://github.com/lumpen-mya/claude-handoff/tree/main/benchmarks)

## Turn it off

Ask your agent: "turn off save-my-tokens and put my settings back". In Claude Code do this **before you uninstall**, or left-out tools and the compaction setting stay.

## More

[All features and settings](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.md) · [Codex](https://github.com/lumpen-mya/claude-handoff/blob/main/codex/README.md) · [Cursor](https://github.com/lumpen-mya/claude-handoff/blob/main/cursor/README.md) · [Grok Build](https://github.com/lumpen-mya/claude-handoff/blob/main/grok/README.md) · [Antigravity](https://github.com/lumpen-mya/claude-handoff/blob/main/antigravity/README.md) · [Issues](https://github.com/lumpen-mya/claude-handoff/issues)

---
## 한국어

**코딩 에이전트의 토큰을 최대 51% 줄입니다. 성능은 그대로입니다.**

**Claude Code, Codex, Grok Build(옛 Cursor), Antigravity**에서 쓰는 무료 플러그인입니다. 여러 논문과 [Microsoft TokenEconomizer](https://github.com/microsoft/TokenEconomizer)의 방식으로 만들었습니다.

### 얼마나 줄어드나

**Claude Code**에서 같은 일을 플러그인 없이 할 때와 켜고 할 때를 비교했습니다.

| | 토큰 | 비용 | 성능 |
|---|---|---|---|
| **짧은 작업**: 요청 하나로 끝나는 일 | **−51%** | **−32%** | 문제 70개 중 55 → 55 |
| **중간 작업**: 대화 하나에 요청 20개 | **−31%** | **−17%** | 문제 160개 중 133.4 → 133.6 |
| **긴 작업**: 대화 하나로 프로젝트 전체 | **−32%** | **−12%** | 시험 851개 중 851 → 851 |

**다른 에이전트**

| | 절약 | 잰 작업 |
|---|---|---|
| **Antigravity** | 입력 토큰 **−63%** | 작은 작업 4개 |
| **Grok Build**(옛 Cursor) | 추정 비용 **−11%** | 작은 작업 4개, `cursor-agent`로 잼 |
| **Codex**, Grok Build의 `grok` | 긴 로그가 10분의 1 이하로 줄어듦 | 작업 전체는 아직 재지 않음 |

**[TokenEconomizer](https://github.com/microsoft/TokenEconomizer)와 비교**: 플러그인 없이 쓸 때와 비교한 토큰 / 비용입니다. 셋을 같은 조건에서 함께 쟀습니다(Save My Tokens v0.7.8).

| | 짧은 작업 (문제 70개) | 중간 작업 (프로젝트 8개) | 긴 작업 (3번) |
|---|---|---|---|
| TokenEconomizer | −27% / −8% | −6% / +5% | −2% / −4% |
| Save My Tokens | **−38% / −22%** | **−29% / −16%** | **−35% / −8%** |
| 통과: 없이 · TokenEconomizer · Save My Tokens | 70개 중 56 · 57 · 54 | 160개 중 130 · 131 · 131 | 851개 중 셋 다 851 |

TokenEconomizer의 중간 작업 차이와 긴 작업 토큰 차이, 긴 작업에서 두 플러그인의 비용 차이는 오차 범위입니다. 긴 작업 3번 중 2번은 Save My Tokens가 대화를 압축한 뒤, 처음에 한 번 말한 답변 형식 규칙을 잊었습니다. 위 표와는 다른 날 재서 숫자가 다릅니다([기록](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/experiments/2027-01-02-three-arms.md)).

### 설치

위 [Install](#install)에서 쓰는 에이전트의 명령을 터미널에 붙여넣으세요. 새 세션부터 적용됩니다. Codex는 설치한 뒤 `/hooks`에서 훅을 신뢰해야 작동합니다. `bash`, `python3`, `jq`가 필요합니다.

### 어떻게 줄이나

- **안 쓰는 도구는 뺍니다** (Claude Code). 도구 설명은 요청할 때마다 다시 전송됩니다. 안 쓰는 도구는 빼 두고, 필요해지면 Claude가 되살립니다. 데스크톱 앱에서는 브라우저와 시뮬레이터 도구도 뺍니다.
- **긴 출력은 중요한 부분만 남깁니다** (모든 에이전트). 전체는 파일에 남습니다.
- **긴 대화는 줄여서 이어 갑니다** (모든 에이전트). 짧은 노트로 새 대화에 넘깁니다. Claude Code에서는 압축도 일찍 해서, 13만 토큰을 넘은 뒤의 비용이 33% 줄었습니다.

### 어떻게 쟀나

공개 벤치마크를 양쪽 모두 같은 모델(Claude Sonnet 5.5)로 풀었습니다.

- **짧은 작업**: SWE-Bench Verified(sympy) 문제 70개를 한 번씩. 토큰 절약의 95% 신뢰구간은 45~58%입니다.
- **중간 작업**: Web-Bench 프로젝트 8개를 54세션으로 재고 프로젝트별로 평균. 95% 신뢰구간은 28~35%입니다.
- **긴 작업**: 파이썬 라이브러리 jinja를 빈 함수에서 요청 25개로 완성. 한 번씩만 재서 신뢰구간은 없습니다.

[결과](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.ko.md) · [스크립트와 원자료](https://github.com/lumpen-mya/claude-handoff/tree/main/benchmarks)

### 끄기

에이전트에게 「save-my-tokens 끄고 설정을 원래대로 돌려 줘」라고 하세요. Claude Code에서는 **지우기 전에** 먼저 해야 빼 둔 도구와 압축 설정이 남지 않습니다.

[모든 기능과 설정](https://github.com/lumpen-mya/claude-handoff/blob/main/docs/details.ko.md) · [문의](https://github.com/lumpen-mya/claude-handoff/issues)

## License
MIT
