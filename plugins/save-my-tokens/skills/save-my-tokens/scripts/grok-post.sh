#!/bin/bash
# Grok Build only: its hooks run one after the other, about 0.1 s each, so the four checks of a finished command
# start together here and their answers are put into one.
d=$(dirname "$0"); in=$(cat)
run() { printf '%s' "$in" | "$@" 2>/dev/null; }
jq -cs 'def all(f): [.[] | f // empty] | join("\n");
  if length == 0 then empty else
    {systemMessage: all(.systemMessage), hookSpecificOutput: ({hookEventName: "PostToolUse",
      additionalContext: all(.hookSpecificOutput.additionalContext)} + ([.[].hookSpecificOutput
      | select(has("updatedToolOutput")) | {updatedToolOutput}] | add // {}))}
    | del(.systemMessage | select(. == "")) | del(.hookSpecificOutput.additionalContext | select(. == "")) end' \
  <(run python3 -I "$d/compact.py" --post) <(run python3 -I "$d/loop-guard.py") \
  <(run python3 -I "$d/repo-facts.py" --tool) <(run bash "$d/context-size-guard.sh")
exit 0
