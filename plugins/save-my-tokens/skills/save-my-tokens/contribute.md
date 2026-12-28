# Changing this plugin and sending it back

For when the user wants to improve save-my-tokens, or a fault in it turned up while working. Repository: `lumpen-mya/claude-handoff` (public, MIT).

Ask before each step that others can see: the fork, the push, the pull request. One yes covers one step.

1. **Never edit the installed copy** (`~/.claude/plugins/cache/…`): the next update replaces it.
2. Fork and clone: `gh repo fork lumpen-mya/claude-handoff --clone`, then a new branch. One change per branch.
3. Make the smallest change that fixes it. The root `README.md` and `plugins/save-my-tokens/README.md` are the same file twice: change both. Leave the version numbers alone.
4. Run the changed script on input like the one that failed, before and after. A claim about tokens or cost needs a measurement (`benchmarks/`); without one, say that it was not measured.
5. `python3 <skill>/scripts/check-plugin.py <clone>` must print `ok`: syntax, equal READMEs and versions, no home paths, mail addresses or keys in the added lines. It cannot recognise text from a conversation: read the diff for that yourself.
6. Show the user the title and text of the pull request: what went wrong, what changed, what was checked, what was not. After their yes: `git push -u origin <branch>` and `gh pr create --repo lumpen-mya/claude-handoff`.

Fault found, but no wish to fix it: offer an issue instead (`gh issue create --repo lumpen-mya/claude-handoff`), under the same rules.
