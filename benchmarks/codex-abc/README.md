# Codex A/B/C: does the plugin help GPT, or get in its way?

**Not run with a real model yet.** The size measurements in [codex/](../../codex/README.md) show what Codex sends; they cannot show whether GPT still solves the task with less. This runs the same tasks in Codex with three setups: no plugin, the plugin at v0.6.1 (folding has no effect in Codex there), and the plugin with Codex support.

| Task | What it is | Why it is here |
|---|---|---|
| `suite` | three small bugs, 3,600 test cases, 70 failures in the middle | long output |
| `build` | three mistakes in a 900-target build, found one at a time | long output, the error at its end |
| `modules` | eight small modules, each checked before the next | many requests |
| `quiet` | one function, almost no output | nothing for the plugin to save |

- Same model and effort everywhere, a fresh `CODEX_HOME`, home folder and task folder per run, setups next to each other in rotating order, 3 rounds: 36 runs, very roughly 20M input tokens (half or double is possible; most of it cached).
- `grade.py` gets the task name and a folder with a random name, never the setup, and uses its own hidden cases.
- Per run, `results.jsonl` holds: passed or not, requests, input, cached, cache-write and output tokens as Codex recorded them (subagents included), wall time, outputs that were folded. Failed runs stay in. A run without any answer from the model (usage limit, sign-in, network) is listed apart and repeated on the next start.
- Hooks run without the `/hooks` trust step (`--dangerously-bypass-hook-trust`), in all setups.

```
python3 run.py                         # size of the comparison, runs nothing
python3 run.py --dry-run               # everything against a stand-in server: no sign-in, no cost
mkdir -p ~/codex-abc-login && CODEX_HOME=~/codex-abc-login codex -c 'cli_auth_credentials_store="file"' login
caffeinate -i python3 run.py --go --login ~/codex-abc-login
```
The sign-in file is copied into each run's throwaway home and deleted when the run ends. It is not shown or stored anywhere else. Sign in to a folder of its own, shortly before the start: the script refuses a sign-in older than 5 days, because Codex would renew it inside a copy. `--setups plain,codex-support,light` adds the `light` profile of codex/README.md.

The numbers of a dry run say nothing about GPT: the stand-in repairs every task with the reference answer.
