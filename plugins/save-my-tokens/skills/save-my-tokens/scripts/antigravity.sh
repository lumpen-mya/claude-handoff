#!/bin/bash
# Antigravity only: it asks before every model call, and only the first one of a turn needs an answer. This says so
# in 0.01 seconds; starting Python would take 0.1.
in=$(cat)
[[ $in =~ \"invocationNum\":\ *[1-9] ]] && { echo '{}'; exit; }
printf '%s' "$in" | python3 -I "$(dirname "$0")/antigravity.py"
