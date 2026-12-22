# Using save-my-tokens with Codex (unofficial, untested)

Codex reads the same `SKILL.md` skill format, so the rules and the handoff-note workflow can be copied over. The rest of the plugin is Claude Code only.

## What works
- `plugins/save-my-tokens/skills/save-my-tokens/` (`SKILL.md`, `reference.md`) — the rules and the note format.

## What does not carry over
- Plugin install (`/plugin marketplace add`) — Claude Code only.
- `agents/*.md` subagents (lead, workers, reviewer, helper, runner) — Codex defines subagents as TOML files, so they would need to be rewritten.
- Hooks (`lead-gate`, `context-size-guard`, `idle-cache-guard`, `compact.py`, `loop-guard.py`, `repo-facts.py`) — Claude Code hook format; not ported.
- `agents.md` (lead, workers, scope hooks) does not apply; `SKILL.md` (main-session rules and the handoff note) does.

## Install
Type this in the Codex prompt (not in a shell), then check with `/skills`; restart Codex if it does not appear:

```
$skill-installer install https://github.com/lumpen-mya/claude-handoff/tree/main/plugins/save-my-tokens/skills/save-my-tokens
```

Based on the [Codex skills docs](https://developers.openai.com/codex/skills); not tested by the author.

## Measurements
All savings figures in the main README (×0.68 etc.) were measured on Claude Code only. They are not measured on Codex.

---

# Codex에서 쓰기 (비공식, 미검증)

Codex도 같은 `SKILL.md` 형식을 읽어서 규칙과 handoff 노트 방식은 복사해 쓸 수 있습니다. 나머지는 Claude Code 전용입니다.

- **되는 것**: `plugins/save-my-tokens/skills/save-my-tokens/` (`SKILL.md`, `reference.md`) — 규칙과 노트 형식
- **안 되는 것**: 플러그인 설치, `agents/*.md` 서브에이전트(Codex는 TOML 형식이라 다시 작성 필요), 훅 4개(Claude Code 훅 형식), `agents.md`(리드·워커·훅 규칙)
- **설치**: Codex 프롬프트에서 위 `$skill-installer` 명령 입력 (`/skills`로 확인, 안 보이면 재시작)
- **수치**: 메인 README의 절감 수치(×0.68 등)는 Claude Code에서만 쟀고 Codex에서는 재지 않았습니다.
