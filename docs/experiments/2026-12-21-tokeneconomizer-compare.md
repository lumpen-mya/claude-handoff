# save-my-tokens vs. TokenEconomizer — SWE-Bench and Web-Bench (2026-12-21)

Harness: Microsoft TokenEconomizer's own experiment harness (SWE-Bench / Web-Bench), patched locally to bill a
Claude subscription (`claude -p` on an OAuth token) instead of the API, plus save-my-tokens arms installed the way a
user runs it (skill under `~/.claude/skills`, hooks in `~/.claude/settings.json`, a short user `CLAUDE.md`).
Model Sonnet 5.5, Claude Code 2.1.336, seed 0 unless noted. Costs are token-priced estimates.
The measured parts (hooks, tool diet) are Claude Code only; the rules and the note format are portable.

## 1. Short tasks: SWE-Bench, sympy, 60 tasks, one session per task

| Arm | Cost / task | vs. no plugin | Resolved |
|---|---|---|---|
| No plugin | $0.082 | — | 41 |
| TokenEconomizer (all three mechanisms) | $0.059 | −28% | 41 |
| save-my-tokens v0.4.2 (43 tasks, stopped) | — | **+9%** | — |
| v0.4.2 + tool diet | $0.062 | −24% | 39 |
| **v0.4.3** (tool diet + facts limited) | **$0.056** | **−32%** | 38 |
| v0.4.4 (+ difficulty switch) | $0.058 | −29% | 40 |
| **v0.5.1** (facts confirmed by 3 sessions; tool diet after 5 sessions) | $0.061 | −26% | 41 |
| **v0.5.2** (as v0.5.1, tool diet after 2 sessions) | $0.059 | −28% | 40 |
| v0.5.3 (as v0.5.2, Agent and Skill kept) | $0.078 | −5% | 40 |
| **v0.5.4** (both cut again, skill names in the start note) | **$0.058** | **−29%** | 40 |

- The v0.4.2 row cannot be checked: its raw rows were not kept, and SKILL.md said +1% for the same run until v0.7.3.
- **Why v0.4.2 lost:** repo facts filled with per-task fixes ("fixed X in Y") and were injected into every later
  turn: the first-turn prefix grew from +555 to +1,545 tokens over the run, and recording them added Bash calls
  (+8% calls). Output folding barely fired (short outputs).
- **Why TokenEconomizer won:** almost entirely tool pruning — after the first task it kept Bash/Edit/Read/Write and
  dropped 17 tools; the per-call prefix fell from 17.9K to 7.1K tokens. Its other two mechanisms and its
  between-task judge calls added little or cost.
- **Resolved 41 → 38 was noise.** The 4 tasks v0.4.3 missed, re-run 3× per arm: no plugin 5/12, TE 6/12,
  v0.4.3 7/12, v0.4.4 8/12. Hard tasks flip run to run under every arm (one went 0–3 of 3).
- **v0.5.1 (two more ideas from TokenEconomizer):** a fact is shown only once 3 sessions found it
  (learned with no model call from repeated "not there" failures too; dropped when contradicted),
  and a tool is denied only after 10 prompts over 2+ sessions or 5 sessions unused. The first 5
  tasks ran with every tool (+16% there), the other 55 at −30% (v0.4.3 −33%, TE −29%). Only one
  fact formed in 60 tasks (`pytest` is not installed — true there). Hard 4 tasks × 3: 5/12.
- **v0.5.2 puts the tool diet back to 2 unused sessions** (fact confirmation and "a restored tool is
  never denied again" stay). Cost vs. no plugin, bootstrap 95% over tasks: −34% to −21%. The gaps to
  TokenEconomizer (−7% to +9%) and v0.4.3 (−6% to +18%) are within noise, and so is v0.5.1 vs.
  v0.5.2: the slower rule was dropped for lack of a measured benefit, not because it was shown worse.
- `ENABLE_TOOL_SEARCH=true` did not defer the built-in tools in headless runs; only denying them helped.

## 2. Long work: Web-Bench, 61 sequential tasks (calculator, expressjs, zustand)

Each task builds on the previous one; a failed task stops its project.

| Arm | Reached / solved | Total | Per solved | Avg / max context |
|---|---|---|---|---|
| One session, continued (`--resume`) | 59 / 58 | $6.04 | $0.104 | 48.7K / 106K |
| Fresh session per task | 61 / 60 | $11.41 | $0.190 | 25.2K / 40K |
| TokenEconomizer (fresh per task) | 46 / 44 | $6.64 | $0.151 | 14.1K / 30K |
| save-my-tokens v0.4.3 (hand off every task) | 46 / 44 | $6.29 | $0.143 | 14.1K / 23K |
| v0.5.0 rule, no history (21 tools) | 59 / 58 | $5.52 | $0.095 | 47.8K / 96K |
| v0.5.0 rule, prior tool history (5 tools) | 61 / 61 | $5.41 | $0.089 | 37.1K / 106K |
| **v0.5.2, prior tool history (5 tools)** | **61 / 61** | **$5.15** | **$0.084** | 36.3K / 102K |
| v0.5.3, prior tool history (7 tools) | 61 / 61 | $5.66 | $0.093 | 43.9K / 110K |

- Below ~100K, continuing one session beat handing off at every task: cache reads are cheap there, and each fresh
  session pays to rebuild its prefix. Hence v0.5.0: continue while the context is under ~150K, hand off at a
  boundary above it. No run reached 150K, so the switch point itself is not measured yet.
- With prior tool history (the everyday case) the tool diet applies from the first session: −6% vs. no history,
  calculator −29%.
- v0.5.2 vs. the v0.5.0 rule (−5%, 1 run each) is within noise; no fact was confirmed in the long run, so
  fact confirmation is not measured there.
- Difficulty switch (v0.4.4): fired in 2 of 55 sessions, only on tasks every arm solved, at +23–34% cost; the
  tasks that failed never tripped it. Off by default since v0.5.0.

## 3. Leaving tools out and adding them back (v0.5.3, 2026-12-22)
The benchmarks needed none of the cut tools, so they could not show the cost of a missing one. In real use
the diet had cut Skill, Agent and WebSearch in a repository after two sessions that used no tool at all, without
telling anyone. Tested with Sonnet 5.5, 1 run each: removing the deny rule brings a tool back in the same session,
even in the middle of a reply. WebSearch and Skill kept the prompt cache; Agent rewrote about 13.6K of 22.9K tokens.
v0.5.3: opt-in, says what it left out, ignores sessions without tool use, never cuts Agent or Skill. First-turn
prefix 32.8K → 27.2K (24.6K when those two are cut too). 

**Benchmark.** Long work: $0.093 per solved task, −11% vs. one continued session (v0.5.2 −19%). One-prompt sessions:
−5% vs. no plugin (bootstrap 95% −11% to +2%), +32% vs. v0.5.2. Cause, measured in the same containers on 3 tasks
per variant: keeping Skill adds about 3.2K tokens to the first request, 2.5K of them written to the cache anew in every
session; keeping Agent adds 2.1K, 0.55K of them new. A session of 7 calls never earns that back; a long one pays it once.

## 4. A skill list outside the prompt (v0.5.4, 2026-12-22)
Agent and Skill are cut again. The start note names the installed skills; descriptions and paths sit in a file. Wording
decided whether it worked (Sonnet 5.5, one-prompt tests):

| Note | Skill followed when it fits | List opened when none fits |
|---|---|---|
| "FIRST, check the list" | 6/6 | 9 of 31 SWE-Bench tasks |
| "look only when needed", no names | 4/10 | 0/9 |
| **names, "open it only on a match"** | **10/10** | **0/9** |

**Cost.** One-prompt sessions −29% vs. no plugin (95% −34% to −23%), −1.5% vs. v0.5.2. Long work, on tasks both arms
always solved: −19% vs. no plugin (47 tasks), +0.2% vs. v0.5.2.

**Solved counts of the long runs are not a quality ranking.** A project stops at the first task failed twice, and a few
tasks fail on the first try in nearly every run because the tests check things the prompt does not say. zustand task 18 hides two: a
late blog response must not drop the shared post, and the replay board needs the game board's `.chess-pos-r-c` classes.
Runs that reused the game board, or copied those classes, mostly passed; runs that drew a new board without them all failed.

**zustand from scratch, isolated (13 runs).** Each run had its own benchmark checkout and port range.

| Arm | Finished all 20 | Stopped at | Failed first tries fixed on the second | Cost, 19 tasks (without 18) |
|---|---|---|---|---|
| No plugin, continued session | 2 of 5 | 11, 11, 18 | 15/18 | $2.61 |
| v0.5.2 | 2 of 4 | 14, 18 | 19/21 | $2.14 (−18%) |
| **v0.5.4** | **3 of 4** | 18 | 19/20 | $2.18 (−16%) |

Too few runs to rank the arms; no sign that the start note hurts. Section 2's 61 vs. 44 solved (save-my-tokens vs.
TokenEconomizer) rests on such tasks too, one run each.

**Withdrawn.** Earlier the same day v0.5.4 and its earlier wordings finished zustand 0 of 7 times and v0.5.2 4 of 6. Most
of those runs overlapped, and every evaluator process starts at the same port and writes into the same test folder; at least
one lost a try to that. We did not establish how much of the gap it explains. Repeating task 18 alone from a restored session is
withdrawn as well, including its result on two general coding rules: the restored context was about 12K tokens smaller than the
real one, probably the earlier thinking. The rules were not added.

## Lesson
Rules the model is asked to follow were followed unevenly; the same rules enforced by a hook worked. "Suggest
turning off unused tools" saved nothing; denying them automatically after the session saved ~30%. "Do not write
task progress as facts" was ignored; a prefix check in `add` fixed it.

## Not measured
More repeats of the long runs (4–5 per arm on zustand only), the 150K switch point, contexts past 150K, other agents (Codex, Copilot), Opus.
