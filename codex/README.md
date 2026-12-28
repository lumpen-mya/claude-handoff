# Using save-my-tokens with Codex

Checked with Codex CLI 0.180.0 on macOS (zsh) against a local stand-in for the OpenAI server that records every request. That shows what Codex sends to the model, in characters. **How well GPT works with it, and what it saves in real tokens or money, is not measured yet** (the comparison is ready in [benchmarks/codex-abc](../benchmarks/codex-abc/README.md)). The savings figures in the main README are from Claude Code only.

## Install
```
codex plugin marketplace add lumpen-mya/claude-handoff
codex plugin add save-my-tokens@claude-handoff
```
Then start `codex`, open `/hooks` and trust the plugin's hooks: until you do, Codex skips them without an error. After an update that changes a hook, trust it again. The hooks need `python3` and `jq`.

## What works
| | Without | With |
|---|---|---|
| **Long output folded** (6,000-line failing test run) | 41,022 characters, both error lines lost in Codex's own cut | 3,907 characters, both error lines kept, exit status kept, path to the full output |
| **Context notice** at 150K tokens, again every +50K | — | suggests `/compact`, or a note and `/new` if the last compaction did not help |
| **Idle notice** after 60 minutes with 100K+ tokens | — | holds the first message once; send it again to go on |
| **Repeated failure notice**, **repo facts** at session start | — | as in Claude Code |
| The skill: rules and handoff note | — | listed under `/skills` (about 200 characters per request) |

### How folding works here
Codex ignores a hook's replacement output, so a PreToolUse hook puts `. …/codex-fold.sh; ` in front of the command. That file folds what the command's own shell prints, by the same rule as in Claude Code: over 80 lines or 8,000 characters → first 25 lines, last 40 (fewer if they are long), up to 40 error lines. You see this prefix when Codex asks you to approve a command.
- The full output is in the temporary folder (`$TMPDIR/smt-fold.*`), kept 3 days.
- Your `forbidden` and `prompt` rules still apply (tested). A wrapper such as `{ cmd; } | fold` would have hidden the command from them.
- Not folded: file reads (`cat`, `sed`, `nl` …), output already cut or redirected, background commands, programs named in your `allow` rules (Codex would start asking about them again), and anything in a read-only sandbox.
- `HANDOFF_COMPACT=off` turns it off, `HANDOFF_RAW=1` in a command skips that one. `compact.py --stats` does not count Codex.
- `tool_output_token_limit = 2000` alone gave 9,901 characters, but dropped both error lines and kept no full copy. With folding on it adds nothing.

## Leaving tools out (optional, by hand)
First request of a bare install with `gpt-6.2-sol`: 66,689 characters.

| Part | Characters | Setting that removes it |
|---|---|---|
| Codex's own instructions | 26,195 | none worth using |
| Subagents: 6 tools, model list, instructions | 7,782 (8,686 with the text around them) | `[agents]` `enabled = false` |
| Web search | 6,409 | `web_search = "disabled"` |
| Script runner (`exec`) base text | 5,357 | none found |
| Permission and sandbox text | 4,280 | leave it: it tells the model how to ask |
| Running commands (`exec_command`, `write_stdin`, `wait`) | 4,452 | needed |
| Reading MCP resources (3 tools) | 1,720 | none found, present even without an MCP server |
| Asking you a question while it works | 1,544 | `tools.experimental_request_user_input = { enabled = false }` |
| Sending you a message while it works | 914 | none found |
| `sleep`, `view_image` | 446, 372 | `features.sleep_tool`, `features.view_image` = `false` |
| Clock, `apply_patch` | 292, 242 | not worth it, needed |

`features.multi_agent = false` changes nothing with this model; `agents.enabled` is the one that works.

The first two settings are worth having: **66,896 → 51,754 characters (−23%) with the plugin on**. They cost you web search and subagents, so keep them in a profile for sessions that need neither, `~/.codex/light.config.toml`:
```toml
web_search = "disabled"

[agents]
enabled = false
```
Start with `codex -p light`. Resuming that conversation without `-p light` brings web search back; subagents need a new session. The plugin does not set this itself: unlike in Claude Code, the model cannot give a tool back in the middle of a session. The saving is a fixed amount per request, so it matters less as a conversation grows.

Not worth turning off with this model: an MCP server (75 characters, with 20 tools or 40) and skills (about 55 characters each, only names are sent). With `gpt-5.5` one MCP server with 20 tools added 2,025 characters, and the profile above saved only 476.

## What does not carry over
- `agents/*.md` and `agents.md` (lead, workers, scope hooks): Codex defines subagents differently.
- The automatic tool diet, `session_tokens.py`, `compare_sessions.py`: they read or write Claude Code's files.
- The context and idle notices read Codex's session file. OpenAI does not promise its format, so an update of Codex can silence them.
- Not tested: Linux, bash as the login shell inside Codex, Windows (no folding there), the desktop app, a ChatGPT sign-in (it may add tools such as apps).

---

# Codex에서 쓰기

Codex CLI 0.180.0(macOS, zsh)에서, 요청을 기록하는 가짜 서버로 확인했습니다. 모델에 보내는 글자 수만 잰 것이고, **GPT가 일을 잘하는지와 실제 토큰·비용 절감은 아직 재지 않았습니다.** 메인 README의 절감 수치는 Claude Code에서 잰 값입니다.

- **설치**: 위 두 명령을 실행한 뒤 `codex`에서 `/hooks`를 열어 이 플러그인의 훅을 신뢰해 주세요. 그 전에는 오류 없이 건너뜁니다. `python3`와 `jq`가 필요합니다.
- **되는 것**: 긴 출력 접기(6,000줄 테스트 출력 41,022자 → 3,907자, 오류 줄·종료 코드·전체 출력 경로 유지), 맥락 15만 토큰 알림, 60분 휴식 알림, 반복 실패 알림, 저장소 사실, 규칙과 노트 형식.
- **접기 방식**: 명령 앞에 `. …/codex-fold.sh; `를 붙입니다. 사용자의 `forbidden`·`prompt` 규칙은 그대로 적용됩니다. 파일 읽기, 백그라운드 명령, `allow` 규칙에 있는 프로그램, 읽기 전용 샌드박스에서는 접지 않습니다. 끄기는 `HANDOFF_COMPACT=off`.
- **도구 빼기(선택, 직접 설정)**: 웹 검색과 서브에이전트를 빼면 첫 요청이 66,896자 → 51,754자(−23%)로 줄어듭니다. 위 `light.config.toml`을 만들고 `codex -p light`로 시작하세요. 대화 중간에 모델이 스스로 되살릴 수 없어서 자동으로 켜지 않습니다.
- **효과 없는 것**: `gpt-6.2-sol`에서는 MCP 서버(75자)나 스킬(개당 약 55자)을 꺼도 거의 줄지 않습니다.
- **안 되는 것**: `agents/*.md` 서브에이전트, 자동 도구 정리, 토큰 집계 스크립트. 세션 파일 형식은 OpenAI가 보장하지 않아 Codex 업데이트 뒤 알림이 멈출 수 있습니다.
