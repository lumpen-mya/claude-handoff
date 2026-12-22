#!/bin/bash
input=$(cat)
t=$(printf '%s' "$input" | jq -r '.tool_input.subagent_type // empty')
case "$t" in eum-lead|handoff-lead|*:handoff-lead) ;; *) exit 0 ;; esac
printf '%s' "$input" | jq -r '.tool_input.prompt // ""' | grep -q '리드 사유:' && exit 0
jq -n --arg r "리드 호출 차단: 구현·조사는 메인이 직접 한다(측정상 리드는 비용↑·경계 조건 누락). 꼭 리드가 필요하면 프롬프트에 '리드 사유: 병렬(사용자 승인)|장시간 30분↑|사용자 요청|메인 실패 후 Opus' 한 줄을 넣어 다시 호출한다." \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",permissionDecision:"deny",permissionDecisionReason:$r}}'
