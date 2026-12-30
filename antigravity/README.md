# Using save-my-tokens with Google Antigravity (`agy`)

Checked with the Antigravity command line 1.6.4 on macOS (zsh): against a local stand-in server that records every request, and with real runs of Gemini 4 Neon (medium). The savings figures in the main README are from Claude Code, except the ones it names as Antigravity or Cursor.

## Install
From a clone of this repository:
```
agy plugin install ./plugins/save-my-tokens
```
or straight from GitHub (this form was tried with the published version; it needs a version that has this page):
```
agy plugin install https://github.com/lumpen-mya/claude-handoff/tree/main/plugins/save-my-tokens
```
It is on from the next session, in all projects; `agy plugin disable save-my-tokens` turns it off, `agy plugin uninstall save-my-tokens` removes it. For one project only, copy `plugins/save-my-tokens` to `<project>/.agents/plugins/save-my-tokens`. The hooks need `bash`, `python3` and `jq`. If the shell does not find `agy`, it is at `~/.gemini/bin/agy`.

- **Do not use `agy plugin import claude`.** It takes the hooks written for Claude Code; `agy` accepts them, but nothing gets folded. The same happens with a version from before this page.
- `agy plugin validate` lists 7 errors, one for each file in `agents/`. Those are for Claude Code; Antigravity skips them and loads the rest.
- **The Antigravity app and the IDE read the same folders** (`~/.gemini/config/plugins/` and `.agents/plugins/`), according to [their documentation](https://antigravity.google/docs/plugins). So the plugin is on there too. That was not tried.

## Tokens on whole tasks
Four small coding tasks, twice each, Gemini 4 Neon Medium, 24 runs, all solved:

| | Without | Plugin | Plugin + [five-tool agent](light.md) |
|---|---|---|---|
| Total input | 2,969,999 | 1,087,274 (**−63%**) | 714,798 (**−76%**) |
| The same without the largest task | 647,180 | 517,023 (**−20%**) | 369,430 (**−43%**) |
| New input, not from the cache | 402,365 | 276,212 (−31%) | 211,512 (−47%) |

One task with many files makes most of the total, so expect something nearer the second row for everyday work. Only this model and these tasks were measured: [benchmarks/antigravity-abc](../benchmarks/antigravity-abc/README.md).

## What works
| | Without | With |
|---|---|---|
| **Long output folded** (6,000-line failing test run) | 10,240 characters, the error line in the middle lost in Antigravity's own cut | 1,800–2,300, error line and exit status kept, path to the full output |
| The same from a command that went to the background | about 12,000 characters, error line lost | about 1,500, error line kept |
| **Real run**: run that command once, report the error | 52,498 tokens, 2 commands (it had to search the saved file) | 28,191 tokens, 1 command |
| **Real run**: find and fix two bugs with such a test | 69,432 tokens | 60,825 tokens |
| **Real run**: a small task without long output | 57,892 tokens | 58,174 tokens |
| **Context notice** at 150K tokens, again every +50K and after each compaction | — | the model suggests `/compact`, or a note and `/new` |
| **Idle notice** after 60 minutes with 100K+ tokens | — | holds the first message once; send it again to go on |
| **Repeated failure notice** | — | arrives with the third result. In a real run the model stopped there, though it had been told to try six times |
| **Repo facts** | — | at session start. Shared with Claude Code |
| **Short rules** ([rules/AGENTS.md](../plugins/save-my-tokens/rules/AGENTS.md)) | — | in the system prompt of every conversation, once: print only what is needed, read only the lines needed, edit and check in one step |
| The skill: all rules and the handoff note | — | listed among the skills (about 150 tokens per request); the model opens it when asked to, or to hand a conversation over |

The three real runs in this table are one run each, from before the short rules. Tokens are input + cache reads + output. Antigravity's own `total_tokens` leaves cache reads out.

- Folding follows the same rule as in Claude Code: over 80 lines or 8,000 characters → first 25 lines, last 40 (fewer if they are long), up to 40 error lines. The command itself is not changed, so approvals and interactive programs work as before. It reads Antigravity's own file of the whole output and points to it; no second copy is made.
- Long lines: when that comes out longer than Antigravity's own cut and the cut has lost error lines, the result has the first errors that fit, how many more there are, and the path. It is never longer than the cut. If the cut lost no error line, it stays.
- The short rules are there because the model rarely opened the skill by itself. They stay after a compaction and reach subagents and agents with their own tool list. To go without them, delete the folder `rules` in the installed copy; installing again brings it back.
- Not folded: file reads (`cat`, `sed` …, `read_file`), output already cut or redirected, subagent reports. If the file of the full output is missing, Antigravity's cut version stays.
- `HANDOFF_COMPACT=off` turns it off, `HANDOFF_RAW=1` in a command skips that one. `compact.py --stats` counts Antigravity too.
- Each command takes about 0.2–0.3 seconds longer (measured on a busy machine).
- With `-p`, the idle notice ends the run with an error (exit code 3). For scripts that resume old conversations, set `IDLE_GUARD_MIN=100000`.
- A real conversation resumed after 14 minutes still read 88% of its input from the cache. Google does not say how long that lasts.

## Leaving tools out (your choice, not automatic)
First request of a bare install: about 49,600 characters, 33,600 of them the definitions of 15 tools. No setting removes single tools, and `permissions.deny` does not shrink anything. What does work is an agent with its own tool list. [light.md](light.md) has five: read, write and edit files, run commands, manage background commands.
```
mkdir -p ~/.gemini/config/agents && cp antigravity/light.md ~/.gemini/config/agents/
agy --agent light
```
**49,600 → 24,200 characters (−51%)**; the bug-fixing run above took **36,820 tokens instead of 69,432** with this and the plugin. Folding, the notices and the short rules work in it.

| What you lose | Characters |
|---|---|
| `swarm`, `run_workflow` | 6,991 |
| `invoke_subagent`, `define_subagent`, `manage_subagents`, `send_message` | 4,021 |
| `update_steps` (the progress list) | 2,463 |
| `schedule` (timers and repeating prompts) | 2,140 |
| `ask_question` | 1,039 |
| `search_web` | 450 |
| Parts of the system prompt: subagents, slash command hints, built-in skills, where old transcripts are | about 8,000 |

To keep one of them, add its name to `tools:` in the file. Check the spelling: Antigravity's documentation warns that an unknown name can hang the agent.

**A left-out tool does not come back in the same conversation.** The agent is fixed when a conversation starts: `agy -c` without `--agent` keeps the short list, and so does changing the file. In the interactive screen, `/agents` → "Default agent" continues in a copy of the conversation, according to the documentation (not tried). That is why the plugin does not do this by itself.

MCP servers cost little here: Antigravity loads their tools only when they are used, unless you set `"eager": true`.

## What does not carry over, and what is not tested
- `agents/*.md` and `agents.md` (lead, workers, scope hooks), the automatic tool diet, `session_tokens.py`, `compare_sessions.py`.
- The Antigravity app, the IDE and the IDE extensions; how the notices look in the interactive screen; folding inside subagents; Linux and Windows.
- `plugins.json` with a folder outside the project did not load the plugin; a folder inside the project did.
- The notices read Antigravity's transcript file. An update can silence them.

---

# Antigravity에서 쓰기

Antigravity 명령줄(`agy`) 1.6.4(macOS, zsh)에서, 요청을 기록하는 가짜 서버와 실제 Gemini 4 Neon(medium) 몇 번으로 확인했습니다. 메인 README의 절감 수치는 Antigravity나 Cursor라고 적은 것을 빼면 Claude Code에서 잰 값입니다.

- **설치**: 저장소를 받은 폴더에서 `agy plugin install ./plugins/save-my-tokens`를 실행하면 다음 세션부터 모든 프로젝트에서 켜집니다. `bash`, `python3`, `jq`가 필요합니다. `agy plugin import claude`는 쓰지 마세요. Claude Code용 훅을 가져와서 접기가 되지 않습니다. `agy plugin validate`에 나오는 오류 7개는 Claude Code용 에이전트 파일이고, Antigravity는 그 파일만 건너뜁니다.
- **앱과 IDE**도 같은 플러그인 폴더를 읽는다고 문서에 적혀 있습니다. 직접 확인하지는 않았습니다.
- **되는 것**: 긴 출력 접기(6,000줄 테스트 출력 10,240자 → 1,800~2,300자. Antigravity가 스스로 자를 때 사라지던 가운데 오류 줄이 남고, 종료 코드와 전체 출력 경로도 유지), 백그라운드로 넘어간 명령의 출력 접기, 맥락 15만 토큰 알림, 60분 휴식 알림, 반복 실패 알림, 저장소 사실, 규칙과 노트 형식.
- **짧은 규칙**: 필요한 것만 출력하기, 필요한 줄만 읽기, 고치기와 검사를 한 단계로 묶기 같은 핵심 규칙이 모든 대화의 시스템 프롬프트에 한 번 들어갑니다. 압축한 뒤에도 남고, 도구를 줄인 에이전트와 서브에이전트에도 전해집니다. 빼려면 설치된 폴더에서 `rules`를 지우면 됩니다(다시 설치하면 돌아옵니다).
- **줄이 긴 출력**: 접은 글이 Antigravity가 자른 글보다 길어지고 잘린 글에 빠진 오류 줄이 있으면, 들어가는 만큼 첫 오류부터 남기고 나머지 개수와 전체 출력 경로를 적습니다. 잘린 글보다 길어지지 않습니다.
- **작업 전체로 잰 토큰**(작은 코딩 과제 4개를 두 번씩, Gemini 4 Neon Medium, 24번 모두 정답): 총 입력이 플러그인만으로 **−63%**, 도구 5개짜리 에이전트까지 쓰면 **−76%**였습니다. 파일이 많은 과제 하나가 대부분을 차지하고, 그것을 빼면 **−20%**와 **−43%**입니다. 캐시가 아닌 새 입력은 −31%와 −47%입니다. 다른 모델이나 긴 작업에서는 재지 않았습니다. 자세한 표는 [benchmarks/antigravity-abc](../benchmarks/antigravity-abc/README.md)에 있습니다.
- **동작 하나씩 잰 토큰**(입력+캐시+출력, 한 번씩, 짧은 규칙을 넣기 전): 실패하는 명령을 한 번 돌려 오류 보고하기 52,498 → 28,191, 버그 두 개 고치기 69,432 → 60,825, 긴 출력이 없는 작은 일 57,892 → 58,174.
- **도구 빼기(선택, 직접 설정)**: 첫 요청 49,600자 가운데 33,600자가 도구 15개의 설명입니다. 도구를 하나씩 끄는 설정은 없고, 도구 목록을 따로 가진 에이전트를 쓰면 줄어듭니다. `light.md`를 `~/.gemini/config/agents/`에 복사하고 `agy --agent light`로 시작하면 24,200자(−51%)입니다. 버그 고치기는 플러그인과 함께 36,820토큰이었습니다. 웹 검색, 서브에이전트, 워크플로, 예약, 진행 목록, 객관식 질문을 못 쓰게 됩니다.
- **뺀 도구는 같은 대화에서 되살아나지 않습니다.** 에이전트는 대화를 시작할 때 정해지고, `agy -c`로 이어가도 그대로입니다. 그래서 자동으로 빼지 않습니다.
- **`-p`로 오래된 대화를 이어가는 스크립트**: 휴식 알림이 뜨면 종료 코드 3으로 끝납니다. `IDLE_GUARD_MIN=100000`으로 끌 수 있습니다.
- **확인 못 한 것**: 앱과 IDE, 대화형 화면에서 알림이 보이는 모양, 서브에이전트 안에서 접기, Linux와 Windows.
