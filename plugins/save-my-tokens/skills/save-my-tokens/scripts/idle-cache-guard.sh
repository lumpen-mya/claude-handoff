#!/bin/bash
input=$(cat)
tp=$(printf '%s' "$input" | jq -r '.transcript_path // empty')
sid=$(printf '%s' "$input" | jq -r '.session_id // "x"')
# Grok Build leaves the path out here; its session folder is named after the session.
[ -n "$tp" ] || { [ -n "$GROK_PLUGIN_ROOT" ] && tp=$(ls "${GROK_HOME:-$HOME/.grok}"/sessions/*/"$sid"/updates.jsonl 2>/dev/null | head -1); }
[ -n "$tp" ] || exit 0
read -r idle tok ts < <(python3 -I "$(dirname "$0")/session_cache_state.py" "$tp")
[ -n "$idle" ] || exit 0
min=${IDLE_GUARD_MIN:-60}; lim=${IDLE_GUARD_TOKENS:-100000}
[ "$idle" -ge $((min * 60)) ] && [ "$tok" -ge "$lim" ] || exit 0
ls -l /proc/[0-9]*/fd 2>/dev/null | grep -q "/$sid/tasks/" && exit 0
for h in "$HOME/.claude/idle-guard-hold/$sid" "$HOME/.claude/idle-guard-hold/all"; do
  [ -f "$h" ] && [ "$(date +%s)" -lt "$(cat "$h" 2>/dev/null || echo 0)" ] && exit 0
done
mark="${TMPDIR:-/tmp}/claude-idle-guard-$sid"
[ "$(cat "$mark" 2>/dev/null)" = "$ts" ] && exit 0
printf '%s' "$ts" >"$mark"
if [ -n "$PLUGIN_ROOT$GROK_PLUGIN_ROOT" ]; then  # Codex: OpenAI keeps a cache at least 30 minutes, then may drop it. Grok Build: not documented
  jq -n --arg r "$((idle / 60))분 쉬셔서 한 번 멈췄습니다. 같은 메시지를 한 번 더 보내면 그대로 실행됩니다. 다만 캐시가 지워졌을 수 있어 대화 전체(약 $((tok / 1000))k 토큰)를 다시 읽게 됩니다. 아끼려면 새 대화(/new)에서 노트(handoff.md)를 읽고 이어가세요." \
    '{decision:"block", reason:$r}'
  exit 0
fi
cost=$(awk -v t="$tok" 'BEGIN{printf "%.2f", t*8/1e6}')
jq -n --arg r "$((idle / 60))분 쉬셔서 한 번 멈췄습니다. 같은 메시지를 한 번 더 보내면 그대로 실행됩니다. 다만 캐시가 지워져 대화 전체(약 $((tok / 1000))k 토큰)를 다시 읽는 비용이 한 번 듭니다(Opus 기준 약 \$$cost). 아끼려면 새 세션에서 작업 폴더의 handoff.md를 읽고 이어가세요." \
  '{decision:"block", reason:$r}'
