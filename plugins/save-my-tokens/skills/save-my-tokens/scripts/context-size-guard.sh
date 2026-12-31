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
base=$(python3 -I "$(dirname "$0")/session_cache_state.py" "$tp" --after-compact)
[ "$(cat "$mark" 2>/dev/null)" = "$bucket $base" ] && exit 0  # once per step, and again after each compaction
printf '%s' "$bucket $base" >"$mark"
cost=$(awk -v t="$tok" 'BEGIN{printf "%.2f", t*0.2/1e6}')  # Opus 5.5 and 5.6 cache read, $0.20 per million
ev=UserPromptSubmit
[ -n "$GROK_PLUGIN_ROOT" ] && ev=PostToolUse  # Grok Build drops what a prompt hook says, so it asks after a command
if [ -n "$PLUGIN_ROOT$GROK_PLUGIN_ROOT" ]; then  # Codex, Grok: other prices, /compact takes no text, /new starts a fresh session
  fresh="새 노트 파일(40줄 이내, 아직 맞고 필요한 것만, 앞 노트는 경로 한 줄)을 쓰고, 답 끝에 새 대화(/new)와 거기에 붙여 넣을 한 줄(노트 경로 포함)을 코드 블록으로 권한다"
  ctx="맥락이 약 $((tok / 1000))k 토큰이고 매 요청마다 다시 읽는다. 지금 작업이 끝나는 지점(커밋 직후·답을 다 한 뒤)에서 "
  if [ "${base:-0}" -ge "${CONTEXT_GUARD_FLOOR:-$((lim * 2 / 3))}" ]; then
    ctx="$ctx$fresh. 이 대화는 지난 압축 직후에도 약 $((base / 1000))k에서 다시 시작했으므로 /compact는 권하지 않는다."
  else
    ctx="${ctx}답 끝에 /compact를 권한다. 다음 일이 지금 일과 이어지지 않으면 대신 $fresh."
  fi
  ctx="$ctx 작업 중간이면 이번 답에는 넣지 말고 경계에서 권한다. 사용자 허락 없이 새 대화를 시작하지 않는다."
  msg="맥락 약 $((tok / 1000))k 토큰 — 작업 경계에서 /compact 하거나 새 대화(/new)로 넘기세요."
elif [ "${base:-0}" -ge "${CONTEXT_GUARD_FLOOR:-$((lim * 2 / 3))}" ]; then
  # Compacting did not help here: the session came back large, so only a fresh session makes it small.
  ctx="맥락이 약 $((tok / 1000))k 토큰(매 턴 다시 읽음, 캐시 적중 기준 Opus 약 \$$cost/턴). 이 대화는 지난 압축 직후에도 약 $((base / 1000))k에서 다시 시작했으므로 /compact를 권하지 않는다. 지금 작업이 끝나는 지점(커밋 직후·답을 다 한 뒤)에서 새 노트 파일(40줄 이내, 아직 맞고 필요한 것만, 앞 노트는 경로 한 줄)을 쓰고, 답 끝에 새 대화로 넘기자고 권한다: 데스크톱 앱이면 맥락을 공유하지 않는 새 세션(fresh)을 제안하고, 그 밖에선 새 대화에 붙여 넣을 한 줄(노트 경로 포함)을 코드 블록으로 준다. 사용자 허락 없이 새 세션을 시작하지 않는다. 작업 중간이면 이번 답에는 넣지 말고 경계에서 권한다."
  msg="맥락 약 $((tok / 1000))k 토큰 — 압축해도 약 $((base / 1000))k에서 다시 시작하는 대화입니다. 작업 경계에서 새 대화로 넘기세요."
else
  ctx="맥락이 약 $((tok / 1000))k 토큰(매 턴 다시 읽음, 캐시 적중 기준 Opus 약 \$$cost/턴). 지금 작업이 끝나는 지점(커밋 직후·답을 다 한 뒤)에서, 답 끝에 압축을 권하고 사용자가 그대로 복사할 한 줄을 코드 블록으로 준다: /compact <남길 것>. <남길 것>은 이 대화에서 압축 뒤에도 살아 있어야 할 것만 쉼표로: 기다리는 결과·남은 일, 지킬 결정, 미정으로 둘 것(예: /compact 리랭커 입력 키우기 시험 결과 대기, Apple 단독 비공개, Kanana 미정 유지). 끝난 일·과정 설명은 넣지 않는다. 작업 중간이면 이번 답에는 넣지 말고 경계에서 권한다. 1시간 넘게 쉬었으면 압축 대신 handoff.md를 쓰고 새 세션."
  msg="맥락 약 $((tok / 1000))k 토큰 — 작업 경계에서 /compact 문구를 받아 압축하세요."
fi
jq -n --arg m "$msg" --arg c "$ctx" --arg e "$ev" \
  '{systemMessage:$m, hookSpecificOutput:{hookEventName:$e, additionalContext:$c}}'
