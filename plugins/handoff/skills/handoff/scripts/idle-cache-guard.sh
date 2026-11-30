#!/bin/bash
# UserPromptSubmit 훅: 1시간 넘게 쉬어 프롬프트 캐시가 만료됐고 맥락이 크면 한 번 막고 알린다.
# 같은 메시지를 다시 보내면 통과(같은 마지막 응답 기준으로 한 번만 경고). API 호출 없음.
# 기준 조정: IDLE_GUARD_MIN(기본 60분), IDLE_GUARD_TOKENS(기본 100000)
input=$(cat)
tp=$(printf '%s' "$input" | jq -r '.transcript_path // empty')
sid=$(printf '%s' "$input" | jq -r '.session_id // "x"')
[ -n "$tp" ] || exit 0
read -r idle tok ts < <(python3 -I "$(dirname "$0")/session_cache_state.py" "$tp")
[ -n "$idle" ] || exit 0
min=${IDLE_GUARD_MIN:-60}; lim=${IDLE_GUARD_TOKENS:-100000}
[ "$idle" -ge $((min * 60)) ] && [ "$tok" -ge "$lim" ] || exit 0
mark="${TMPDIR:-/tmp}/claude-idle-guard-$sid"
[ "$(cat "$mark" 2>/dev/null)" = "$ts" ] && exit 0
printf '%s' "$ts" >"$mark"
cost=$(awk -v t="$tok" 'BEGIN{printf "%.2f", t*8/1e6}')
jq -n --arg r "캐시 만료: $((idle / 60))분 쉬었고 맥락이 약 $((tok / 1000))k 토큰입니다. 이어가면 맥락 전체를 캐시에 다시 씁니다(Opus 기준 약 \$$cost). 작업 폴더의 handoff.md로 새 세션을 시작하는 게 쌉니다. 그래도 이어가려면 같은 메시지를 다시 보내세요." \
  '{decision:"block", reason:$r}'
