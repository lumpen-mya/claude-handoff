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
  jq -n --arg r "$((idle / 60))분 쉬었고 맥락이 약 $((tok / 1000))k 토큰입니다. 캐시가 지워졌을 수 있어, 이어가면 맥락 전체를 다시 쓰게 됩니다. 노트(handoff.md)가 있으면 새 대화(/new)에서 이어가는 게 쌉니다. 그래도 이어가려면 같은 메시지를 다시 보내세요." \
    '{decision:"block", reason:$r}'
  exit 0
fi
cost=$(awk -v t="$tok" 'BEGIN{printf "%.2f", t*8/1e6}')
jq -n --arg r "캐시 만료: $((idle / 60))분 쉬었고 맥락이 약 $((tok / 1000))k 토큰입니다. 이어가면 맥락 전체를 캐시에 다시 씁니다(Opus 기준 약 \$$cost). 작업 폴더의 handoff.md로 새 세션을 시작하는 게 쌉니다. 그래도 이어가려면 같은 메시지를 다시 보내세요." \
  '{decision:"block", reason:$r}'
