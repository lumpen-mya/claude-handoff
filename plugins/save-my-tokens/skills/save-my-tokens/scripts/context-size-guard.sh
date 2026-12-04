#!/bin/bash
# UserPromptSubmit 훅: 맥락이 커지면 막지 않고 경고만 한다(systemMessage). 같은 구간에서는 한 번만.
# 작업 경계(커밋 직후·다른 일로 넘어갈 때)에 handoff.md를 쓰고 새 세션으로 넘기라는 알림이다. API 호출 없음.
# 기준 조정: CONTEXT_GUARD_TOKENS(기본 150000), CONTEXT_GUARD_STEP(기본 50000 — 이만큼 더 커질 때마다 다시 알림), CONTEXT_GUARD=off
[ "${CONTEXT_GUARD:-on}" = "off" ] && exit 0
input=$(cat)
tp=$(printf '%s' "$input" | jq -r '.transcript_path // empty')
sid=$(printf '%s' "$input" | jq -r '.session_id // "x"')
[ -n "$tp" ] || exit 0
read -r idle tok ts < <(python3 -I "$(dirname "$0")/session_cache_state.py" "$tp")
[ -n "$tok" ] || exit 0
lim=${CONTEXT_GUARD_TOKENS:-150000}; step=${CONTEXT_GUARD_STEP:-50000}
[ "$tok" -ge "$lim" ] || exit 0
bucket=$(( (tok - lim) / step ))
mark="${TMPDIR:-/tmp}/claude-context-guard-$sid"
[ "$(cat "$mark" 2>/dev/null)" = "$bucket" ] && exit 0
printf '%s' "$bucket" >"$mark"
cost=$(awk -v t="$tok" 'BEGIN{printf "%.2f", t*0.5/1e6}')
jq -n --arg m "맥락이 약 $((tok / 1000))k 토큰입니다. 매 턴 이만큼 다시 읽습니다(캐시 적중 기준 Opus 약 \$$cost/턴). 지금 하는 작업이 끝나는 지점(커밋 직후)에서 handoff.md를 쓰고 새 세션으로 넘기세요. 작업 중간에는 압축·전환하지 마세요." \
  '{systemMessage:$m}'
