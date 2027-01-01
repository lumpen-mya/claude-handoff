# Using save-my-tokens with the Grok Build app (formerly Cursor)

Cursor became the Grok Build app on 2026-11-30; its folder is still `~/.cursor`. For the terminal tool `grok`, see [grok/](../grok/README.md). Below, "Cursor" is the version that was tested.

Checked with the Cursor command line (`cursor-agent` 2026.07.23) on Linux (zsh), with real runs of GPT-6.2 Sol (medium). **The desktop app was not tried.**

## Install
Cursor loads plugins from `~/.cursor/plugins/local/`:
```
git clone https://github.com/lumpen-mya/claude-handoff
mkdir -p ~/.cursor/plugins/local
cp -r claude-handoff/plugins/save-my-tokens ~/.cursor/plugins/local/
```
It is on from the next session, in all projects. Copy the folder: **a symbolic link is ignored without an error.** To update, delete the copy and copy again; to remove it, delete the copy. For a single run: `cursor-agent --plugin-dir <folder>`. The hooks need `python3`, and `bash` or `zsh` as the login shell.

## What it saves
Four small coding tasks, GPT-6.2 Sol medium, all 40 runs solved. Estimated cost per run, at OpenAI's list price:

| | Without (4 runs each) | With, as installed (2 runs each) | With, rules in the project's `AGENTS.md` (4 runs each) |
|---|---|---|---|
| `suite` (long failing test output) | $0.077 | $0.075 (−3%) | $0.075 (−3%) |
| `build` (long build output) | $0.077 | $0.070 (−9%) | $0.064 (−17%) |
| `modules` (many files) | $0.141 | $0.111 (−21%) | $0.114 (−19%) |
| `quiet` (short output) | $0.041 | $0.043 (**+5%**) | $0.045 (**+9%**) |
| **Mean** | **$0.084** | **$0.075 (−11%)** | **$0.074 (−11%)** |

- **Short tasks cost a little more**: the rules are read, and there is nothing to save.
- Much less than with Gemini 4 Neon (−63% input): GPT-6.2 Sol already asks for short output by itself. Total input went down 6–9%.
- Few runs and small tasks: this shows a direction, not an exact figure, and says little about real projects. Details: [benchmarks/cursor-abc](../benchmarks/cursor-abc/README.md).

## What works
- **Long output folded**: over 80 lines or 8,000 characters → first 25 lines, last 40, up to 40 error lines, the exit status and the path of the full text. `seq 1 5000` with an error: 58,061 → 1,095 characters in Cursor's record of the result.
- **The short rules** ([rules/AGENTS.md](../plugins/save-my-tokens/rules/AGENTS.md)) at the start of each session.
- **The skill**, with the handoff note.

Cursor cannot replace a shell result, so a `preToolUse` hook puts `. …/codex-fold.sh; ` in front of the command, as for [Codex](../codex/README.md). The hook gives no permission: whether a command may run stays your own setting. If you allow single commands by name, Cursor may ask again because of this prefix; that was not tried. `HANDOFF_COMPACT=off` turns folding off, `HANDOFF_RAW=1` in a command skips that one.

## What does not
The context, idle and repeated-failure notices, repo facts, the automatic tool diet and the subagents of `agents/`.
