# Codex only: put in front of a command by `compact.py --pre`, so it runs in the command's own shell (zsh or
# bash) and folds what the rest of that shell prints. Exit status, stdin and working directory stay the
# command's own. If anything is missing (a read-only sandbox, no python3, a real terminal) nothing is folded.
if [ ! -t 1 ] && command -v python3 >/dev/null 2>&1 &&
  __smt_d=${TMPDIR:-/tmp} && __smt_d=$(mktemp -d "${__smt_d%/}/smt-fold.XXXXXX" 2>/dev/null) && mkfifo "$__smt_d/in" 2>/dev/null; then
  exec 8>&1
  [ -z "$ZSH_VERSION" ] || unsetopt bg_nice  # its nice() is refused in the sandbox, with a message
  { python3 -I "$(dirname "${BASH_SOURCE:-$0}")/compact.py" --pipe "$__smt_d" 2>/dev/null || cat; } <"$__smt_d/in" >&8 &
  __smt_p=$!
  exec >"$__smt_d/in" 2>&1
  trap 'printf %s "$__smt_d"; exec >&8 2>&8; wait $__smt_p' EXIT  # its folder's name marks the end
fi
