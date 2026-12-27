# Grok A/B/C: does the plugin help in Grok Build, or get in the way?

**Not run with a real model yet.** The size measurements in [grok/](../../grok/README.md) show what Grok sends; they cannot show whether the model still solves the task with less. This runs the four tasks of [codex-abc](../codex-abc/README.md) (`suite`, `build`, `modules`, `quiet`), with the same grader, in three setups:

| Setup | |
|---|---|
| `plain` | Grok without the plugin |
| `plugin` | with the plugin of this checkout |
| `plugin-light` | with the plugin, and ten tools left out (`--disallowed-tools`, see grok/README.md) |

`--setups` also takes `plain-light`, to see what leaving tools out does alone.

```
python3 run.py                         # size of the comparison, runs nothing
python3 run.py --dry-run               # everything against a stand-in server: no sign-in, no cost, about 1.5 minutes
mkdir -p ~/grok-abc-login && GROK_HOME=~/grok-abc-login grok login
caffeinate -i python3 run.py --go --login ~/grok-abc-login
```
- First round: 4 tasks × 3 setups × 1 = **12 runs, very roughly 6M input tokens** (half or double is possible; most of it cached). One run per cell shows breakage and large differences, not small ones; `--runs 3` goes on from there and keeps the finished runs. `--model` (default `grok-4.7`), `--effort`, `--tasks`.
- **One sign-in, never copied.** Grok renews its sign-in by itself, and a renewal inside a copy could end the original. So all runs use the one signed-in folder, one after the other. The plugin is not installed there: each run gets a home folder of its own, and Grok picks the plugin up from its `~/.claude`. The script checks that a sign-in file exists and does not open it; from that folder it reads only the session files of its own runs. Grok's messages are stored with mail addresses and long keys blanked.
- The task folder has a random name; the grader gets that and the task name, never the setup, and uses its own hidden cases. Setups run next to each other in rotating order.
- Runs are unattended (`--always-approve`) in Grok's `workspace` sandbox, which limits writing to the task folder, Grok's folder and the temporary folders, without cross-session memory, at most 80 turns and 20 minutes each.
- Per run, `results.jsonl` holds: passed or not, model requests, input, cached and output tokens and cost as Grok reports them, wall time, folded outputs. Grok leaves out its small requests for a title and a summary line. Failed runs stay in. A run without an answer from the model (sign-in, usage limit, network), or one where the plugin did not load as planned, is listed apart and repeated on the next start; two in a row stop the comparison.

The numbers of a dry run say nothing about a real model: the stand-in repairs every task with the reference answer.
