#!/bin/bash
# PreToolUse(Bash) 훅: 긴 출력을 줄여서 보여 준다(RTK와 같은 일, 별도 바이너리 없이).
# 명령을 { 원래 명령 } > 로그 로 감싸고, compact.py가 짧으면 그대로, 길면 앞·뒤·오류 줄만 + 전체 로그 경로를 보여 준다.
# 근거: 도구 결과는 이후 모든 턴에서 입력으로 다시 읽힌다 → 결과를 줄이는 게 비용 절감 1순위(SKILL.md).
# 끄기: 환경 변수 HANDOFF_COMPACT=off, 한 번만 끄기: 명령에 HANDOFF_RAW=1 을 넣는다.
# 권한: permissionDecision을 넣지 않는다(자동 허용 안 함). 권한 확인은 원래 흐름 그대로.
[ "${HANDOFF_COMPACT:-on}" = off ] && exit 0
input=$(cat)
cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty')
[ -z "$cmd" ] && exit 0
[ "$(printf '%s' "$input" | jq -r '.tool_input.run_in_background // false')" = true ] && exit 0
# 권한 검사는 바뀐 명령으로 한다(2026-12-01 실측: default 모드에선 { } 묶음이 「실행 전 확인 불가」로 막히고
# 허용 목록 Bash(npm test:*) 같은 규칙에도 안 맞는다). 그래서 권한 검사가 없는 bypassPermissions에서만 감싼다.
# 다른 모드에서도 쓰려면 HANDOFF_COMPACT=always (권한 묻는 횟수가 늘 수 있음).
mode=$(printf '%s' "$input" | jq -r '.permission_mode // empty')
[ "$mode" = bypassPermissions ] || [ "${HANDOFF_COMPACT:-on}" = always ] || exit 0

# 감싸면 안 되는 명령: 이미 줄였거나(파이프 head/tail/wc/grep, 파일로 보냄), 정확한 원문이 필요하거나,
# 셸을 먼저 끝낼 수 있는 것(exit·exec·set -e: 줄이기 전에 셸이 끝나 출력을 잃는다).
case "$cmd" in
  *HANDOFF_RAW=1*|*__hc_log*) exit 0 ;;
esac
printf '%s' "$cmd" | grep -Eq '(^|[;&|({[:space:]])(exit|exec|logout)([[:space:];)}]|$)|set -[a-z]*e|set -o errexit|errexit' && exit 0
printf '%s' "$cmd" | grep -Eq '\|[[:space:]]*(head|tail|wc|less|more)\b|(^|[^0-9&])>[[:space:]]*[^&[:space:]]' && exit 0
first=$(printf '%s' "$cmd" | sed -E 's/^[[:space:]]*(cd [^;&]*(;|&&)[[:space:]]*)*//; s/^([A-Za-z_][A-Za-z0-9_]*=[^[:space:]]*[[:space:]]+)*//' | awk '{print $1}')
case "$first" in
  cat|head|tail|sed|awk|less|more|echo|printf|jq|base64|xxd|od|pbcopy|pbpaste|true|false|cd|export|source|.|claude|vim|nano|ssh|sudo) exit 0 ;;
esac

py="$(cd "$(dirname "$0")" && pwd)/compact.py"
wrapped='__hc_log="$HOME/.claude/handoffs/logs/bash-$(date +%Y%m%d-%H%M%S)-$RANDOM.log"; mkdir -p "$HOME/.claude/handoffs/logs"; {
'"$cmd"'
} >"$__hc_log" 2>&1 </dev/null; __hc_rc=$?; python3 '"'$py'"' "$__hc_log" "$__hc_rc"; (exit $__hc_rc)'

printf '%s' "$input" | jq --arg c "$wrapped" \
  '{hookSpecificOutput:{hookEventName:"PreToolUse",updatedInput:(.tool_input + {command:$c})}}'
