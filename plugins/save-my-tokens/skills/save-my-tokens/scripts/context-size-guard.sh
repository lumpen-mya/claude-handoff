#!/bin/bash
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
ctx="맥락이 약 $((tok / 1000))k 토큰(매 턴 다시 읽음, 캐시 적중 기준 Opus 약 \$$cost/턴). 지금 작업이 끝나는 지점(커밋 직후·답을 다 한 뒤)에서, 답 끝에 압축을 권하고 사용자가 그대로 복사할 한 줄을 코드 블록으로 준다: /compact <남길 것>. <남길 것>은 이 대화에서 압축 뒤에도 살아 있어야 할 것만 쉼표로: 기다리는 결과·남은 일, 지킬 결정, 미정으로 둘 것(예: /compact 리랭커 입력 키우기 시험 결과 대기, Apple 단독 비공개, Kanana 미정 유지). 끝난 일·과정 설명은 넣지 않는다. 작업 중간이면 이번 답에는 넣지 말고 경계에서 권한다. 1시간 넘게 쉬었으면 압축 대신 handoff.md를 쓰고 새 세션."
jq -n --arg m "맥락 약 $((tok / 1000))k 토큰 — 작업 경계에서 /compact 문구를 받아 압축하세요." --arg c "$ctx" \
  '{systemMessage:$m, hookSpecificOutput:{hookEventName:"UserPromptSubmit", additionalContext:$c}}'
