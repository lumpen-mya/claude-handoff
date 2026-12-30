# Cursor A/B: does the plugin help GPT-6.2 Sol?

The four tasks and the grader of [codex-abc](../codex-abc/README.md), run with `cursor-agent`. Findings: [cursor/](../../cursor/README.md).

```
CURSOR_API_KEY=... python3 run.py              # 4 tasks x 2 setups x 4 = 32 runs, about $2.50 at list price
python3 run.py --report results/2026-12-30-gpt-6.2-sol-medium.jsonl
```
- Every run gets an empty home and task folder: your own Cursor settings take no part. `--runs`, `--jobs`, `--tasks`, `--setups`, `--model`.
- Runs are unattended (`--force`), in Cursor's sandbox. They cost real usage.
- Dollar figures are computed from the tokens Cursor reports, at GPT-6.2 Sol's list price; a cache write is assumed to cost 1.25 × input.

Setups in the results file: `plain` · `plugin` (as installed) · `plugin-rules-as-file` (folding, and the rules copied to the project's `AGENTS.md`) · `plugin-before-folding` (the rules only). `plugin` ran after the others, not next to them.
