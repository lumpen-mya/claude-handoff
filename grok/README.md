# Using save-my-tokens with Grok Build in the terminal (`grok`)

For the Grok Build app (formerly Cursor), see [cursor/](../cursor/README.md): it loads plugins from another folder.

Checked with the Grok command line 1.0.100 on macOS (zsh) against a local stand-in server that records every request. That shows what Grok sends to the model, in characters, with a stand-in model name. **How well a real model works with it, and what it saves in real tokens or money, is not measured yet** (the comparison is ready in [benchmarks/grok-abc](../benchmarks/grok-abc/README.md)). The savings figures in the main README are from Claude Code only.

## Install
```
grok plugin marketplace add lumpen-mya/claude-handoff
grok plugin install save-my-tokens --trust
```
`--trust` accepts the plugin's hooks; it is on from the next session. The hooks need `python3` and `jq`. (Tried with a local copy of this repository in place of the GitHub name.)

**Already installed in Claude Code? Then Grok has it too.** Grok loads the plugins that `~/.claude/settings.json` enables. Installing it in Grok as well does not run it twice. To keep it out of Grok, put this in `~/.grok/config.toml`:
```toml
[plugins]
disabled = ["save-my-tokens"]
```
Up to v0.6.1 that automatic copy did harm in Grok: folding did nothing, and at the end of a session the tool diet wrote its deny rules into the repository's `.claude/settings.local.json`, where they do not make Grok's requests smaller but do block tools.

## What works
| | Without | With |
|---|---|---|
| **Long output folded** (6,000-line failing test run) | 20,300–24,300 characters, the error line in the middle lost in Grok's own cut | about 1,100 characters, error line kept, exit status kept, path to the full output |
| The same from a command that went to the background (Grok does that after 30 seconds) | 20,500–23,400, error line lost | about 1,600, error line kept |
| **Context notice** at 150K tokens, again every +50K | — | suggests `/compact`, or a note and `/new` if the last compaction did not help. Arrives after a command, not with your message |
| **Idle notice** after 60 minutes with 100K+ tokens | — | holds the first message once; send it again to go on |
| **Repeated failure notice** | — | as in Claude Code |
| **Repo facts** | — | arrive with the first command, not at session start. Shared with Claude Code |
| The skill: rules and handoff note | — | listed among the skills (about 640 characters per request) |

- Grok drops what a hook says at session start or with a prompt, so the notes travel with command results.
- Folding follows the same rule as in Claude Code: over 80 lines or 8,000 characters → first 25 lines, last 40 (fewer if they are long), up to 40 error lines. It reads Grok's own file of the whole output in the session folder and points to it; no second copy is made.
- Not folded: file reads (`cat`, `sed` …), Grok's `read_file` and `grep`, output already cut or redirected, subagent reports.
- `HANDOFF_COMPACT=off` turns it off, `HANDOFF_RAW=1` in a command skips that one. `compact.py --stats` counts Grok too.
- Each command takes about 0.2–0.4 seconds longer (measured on a busy machine). Grok runs hooks one after the other, so the four checks share one.
- Grok compacts by itself at 85% of the context window. With a 200K window that is 170K, soon after the notice.

## Leaving tools out (your choice, not automatic)
First request of a bare install: about 47,500 characters, 39,400 of them the definitions of 25 tools.

| Tools | Characters | What you lose |
|---|---|---|
| `reference_to_video`, `image_to_video`, `image_gen`, `image_edit` | 9,907 | making pictures and video |
| `send_feedback` | 3,823 | feedback drafts for Grok's makers |
| `workflow` | 3,168 | the model starting workflows |
| `scheduler_create`, `scheduler_delete`, `scheduler_list` | 2,700 | repeating prompts |
| `monitor` | 2,263 | watching a script line by line; background commands still work |
| `spawn_subagent` (`--no-subagents`) | 4,119 | subagents |
| `ask_user_question` | 1,520 | multiple-choice questions |
| plan mode, 2 tools | 671 | plan mode |
| reading, searching, editing, running commands, to-do list, MCP | about 11,200 | keep them |

The first ten are worth leaving out for coding: **47,500 → 25,700 characters (−46%), 26,400 with the plugin on**. Put this in your shell's start file and use `grok-light`; it works with `-p` and in the interactive screen:
```
alias grok-light='grok --disallowed-tools reference_to_video,image_to_video,image_gen,image_edit,send_feedback,workflow,scheduler_create,scheduler_delete,scheduler_list,monitor'
```
**A left-out tool does not come back in a running session.** Tried: changing `config.toml` in the middle of a turn, between turns, `/plugins reload`, and a new or reloaded session in the same process; the list stayed as it was at launch, and a call to a missing tool fails with "Tool not found". It comes back when you quit and continue the conversation without the setting: `grok -c`. That is why the plugin does not leave tools out by itself here, as it does in Claude Code.

- `--deny`, `permissions.deny` and `[permission]` rules do not shrink anything: the definition is still sent, only the call is refused.
- In `config.toml`, `[features]` `image_gen = false`, `video_gen = false`, `feedback = false` and `[workflows]` `enabled = false` work too, but `image_edit`, `monitor` and the scheduler stay, and turning workflows off adds an `update_goal` tool.
- `--disable-web-search` changed nothing here: with the stand-in model there was no web search tool to remove.
- MCP servers are cheap in Grok: one with 20 tools added about 180 characters, because the model looks its tools up through `search_tool`.
- **Working in the same repository with Claude Code:** its tool diet writes deny rules to `.claude/settings.local.json`, and Grok obeys that file. `Workflow` in it blocked Grok's `workflow` (tested); `WebSearch` probably blocks web search the same way. Give them back with `python3 -I <skill>/scripts/tool-diet.py --root <repository> restore Workflow WebSearch`.

## What does not carry over, and what is not tested
- `agents/*.md` and `agents.md` (lead, workers, scope hooks), the automatic tool diet, `session_tokens.py`, `compare_sessions.py`.
- **A signed-in session.** Grok's documentation describes a second way it can run a session, its background service (the "daemon route"), with other tool names and result formats. The sizes above are from the other one. Folding there is written from the documentation and only tried with made-up results; `monitor`, `workflow` and the scheduler names in `--disallowed-tools` remove nothing there, according to the documentation.
- Switching the agent in the interactive screen (`/agents`) as a way to change the tool list.
- The context and idle notices read Grok's session file (`updates.jsonl`). An update of Grok can silence them.
- Linux, Windows, bash as the login shell, the desktop app.

---

# Grok Build에서 쓰기

Grok 명령줄 1.0.100(macOS, zsh)에서, 요청을 기록하는 가짜 서버로 확인했습니다. 모델에 보내는 글자 수만 잰 것이고, **실제 모델이 일을 잘하는지와 실제 토큰·비용 절감은 아직 재지 않았습니다.** 메인 README의 절감 수치는 Claude Code에서 잰 값입니다.

- **설치**: 위 두 명령을 실행하면 다음 세션부터 켜집니다. `python3`와 `jq`가 필요합니다. **Claude Code에 이미 설치했다면 Grok도 그대로 불러옵니다.** 원하지 않으면 `~/.grok/config.toml`의 `[plugins] disabled`에 적어 주세요. v0.6.1까지는 이렇게 불러온 플러그인이 Grok에서 접기는 못 하면서, 저장소의 `.claude/settings.local.json`에 도구 금지 규칙만 남겼습니다.
- **되는 것**: 긴 출력 접기(6,000줄 테스트 출력 20,300~24,300자 → 약 1,100자. Grok이 스스로 자를 때 사라지던 가운데 오류 줄이 남고, 종료 코드와 전체 출력 경로도 유지), 백그라운드로 넘어간 명령의 출력 접기, 맥락 15만 토큰 알림, 60분 휴식 알림, 반복 실패 알림, 저장소 사실, 규칙과 노트 형식.
- **다른 점**: Grok은 세션 시작이나 메시지 입력 때 훅이 하는 말을 버립니다. 그래서 맥락 알림과 저장소 사실은 명령 결과에 붙어 전달됩니다. 명령마다 0.2~0.4초쯤 더 걸립니다.
- **도구 빼기(선택, 직접 설정)**: 첫 요청 47,500자 가운데 39,400자가 도구 25개의 설명입니다. 코딩에 거의 안 쓰는 10개를 빼면 25,700자(−46%)로 줄어듭니다. 위 `grok-light` 별칭을 쓰세요. 그림·영상 만들기, 피드백 초안, 워크플로 시작, 반복 예약, 줄 단위 감시를 못 쓰게 됩니다.
- **뺀 도구는 실행 중인 세션에서 되살아나지 않습니다.** 종료한 뒤 `grok -c`로 이어가면 대화는 그대로이고 도구가 돌아옵니다. 그래서 Claude Code와 달리 자동으로 빼지 않습니다.
- **거부 규칙은 효과가 없습니다**: 도구 설명은 그대로 보내고 호출만 막습니다. 같은 저장소에서 Claude Code의 도구 정리가 남긴 규칙도 Grok의 `workflow`를 막습니다.
- **확인 못 한 것**: 로그인한 세션. 문서에는 도구 이름과 결과 형식이 다른 실행 방식(백그라운드 서비스)이 따로 있습니다. 그쪽 접기는 문서를 보고 만들어 가짜 결과로만 시험했습니다.
