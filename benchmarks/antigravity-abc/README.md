# Antigravity A/B: does the plugin help with Gemini models, or get in the way?

**Not run in full yet.** Only `quiet` was, once per setup, to see that the script works with a real model. This runs the four tasks of [codex-abc](../codex-abc/README.md) (`suite`, `build`, `modules`, `quiet`), with the same grader, in two setups:

| Setup | |
|---|---|
| `plain` | Antigravity's command line without the plugin |
| `plugin` | with the plugin of this checkout |

`--setups` also takes `plugin-light` and `plain-light`: the same with the five-tool agent of [antigravity/light.md](../../antigravity/light.md).

```
python3 run.py                     # size of the comparison, runs nothing
python3 run.py --dry-run           # everything against a stand-in server: no sign-in, no cost, half a minute
caffeinate -i python3 run.py --go
```
- First round: 4 tasks × 2 setups × 1 = **8 runs, very roughly 4M input tokens, about 0.4M of them new and the rest cache reads** (half or double is possible). One run per cell shows breakage and large differences, not small ones; `--runs 3` goes on from there and keeps the finished runs. `--model` (default `gemini-4-neon-medium`), `--effort`, `--tasks`.
- **It uses the account `agy` is signed in to, and your own Antigravity settings**, in both setups alike: other plugins, hooks and rules in `~/.gemini/config` take part. The plugin goes into the run's own project folder (`.agents/plugins`); nothing is installed or changed in `~/.gemini`. If save-my-tokens is already active for all projects, the script stops and says how to turn it off for the time being.
- **Runs are unattended and not sandboxed** (`--dangerously-skip-permissions`, 20 minutes each at most). The tasks only need their own temporary folder. `--sandbox` did not stop a command from writing elsewhere when tried together with that option, so it is not used.
- The task folder has a random name; the grader gets that and the task name, never the setup: the `.agents` folder is removed before it looks. It uses its own hidden cases. Setups run next to each other in rotating order.
- The script does one run at a time. To go faster, start it once per task, each with its own `--out` (`--tasks suite --out r-suite` and so on), then `cat r-*/results.jsonl > all.jsonl` and `--report all.jsonl`. The setups of a task still take turns. Never start two with the same `--out`: both would do the same runs. Twelve `agy` processes at once in one home, against a stand-in server, mixed nothing up; how many the account allows is not known, and wall times are then no longer comparable.
- Per run, `results.jsonl` holds: passed or not, model requests, new input, cache reads and output tokens as Antigravity reports them, wall time, folded outputs, subagents started. Failed runs stay in. A run without an answer from the model (sign-in, usage limit, network), or one where the plugin did not load, is listed apart and repeated on the next start; two in a row stop the comparison.
- Each run stays in `agy` as a conversation; `results.jsonl` has the ids for `agy conversations clean <id>`.

The numbers of a dry run say nothing about a real model: the stand-in repairs every task with the reference answer. It leaves `quiet` undone in round 2 on purpose, so that the grader is seen failing something.
