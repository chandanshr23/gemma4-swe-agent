# Gemma 4 Developer Agent: what I learned building a SWE agent on a 31B model

My entry to Kaggle's [Google – The Gemma 4 Developer Agent Competition](https://www.kaggle.com/competitions/gemma-4-developer-agent)
(Sep–Dec 2026): an autonomous agent that reads a GitHub issue, edits the repository and submits a patch,
graded by hidden tests. The model, the harness (`swegemma`, Google ADK) and the hardware (4× L4) were fixed;
an entry is the agent's configuration: prompt, tools, budgets and sampling.

**Result:** private score **0.17**, rank **1,197 of 7,238 teams** (top 17%).

The rank is the least interesting part. This repo is mostly about *why* the agent failed, what that says
about evaluating coding agents, and a tool-call parser bug I reported upstream to vLLM.

---

## Contents

| Path | What it is |
| --- | --- |
| `submissions/` | Build cells for the main versions (each writes `submission.zip` from the competition's sample). Scores in the header of each file. |
| `skill/wb/` | The "workbench" skill: `find` (ranks files by how heavily they use the issue's identifiers), `show`, and `done` (pre-submit checks: compile/import, scratch-file cleanup, missed second occurrence of the changed code). |
| `analysis/` | The scripts behind the findings below. They need `tasks.jsonl` from the competition dataset, which is not included. |
| `results/` | Per-task dev results (`id, resolved, exit_code, tool_calls, duration_s, files`). |

Competition data (tasks, gold patches, traces, adapters) is not included.

---

## Findings

### 1. Half of the failures were tasks whose bug report the agent could not see

Each task's "issue" is the text of the pull request that fixed it. Many PR authors write only a title and
`Fixes <link to the GitHub issue>`. The grader has no network, so the agent never sees the actual bug report.

Solve rate by how much the issue text says (84 dev tasks, links removed):

| Issue text | Tasks | Solved |
| --- | --- | --- |
| under 150 chars | 28 | **3 (11%)** |
| 150–400 | 11 | 4 (36%) |
| 400–1000 | 24 | 13 (54%) |
| over 1000 | 21 | 12 (57%) |

Example: `rich_3935` says only *"fix for padding width, Fixes #3871"*. The linked issue describes a doubled
gap in `Table.grid`; the fix is in `table.py`. The agent spent 31 calls in `padding.py`. Even when my search
tool ranked `table.py` first (`padding x50`), the agent still opened `padding.py`, the file named after the word.

I added a prompt section for short issues (find where the key word is *used*, read the existing tests, write
one probe script that checks invariants on edge-case inputs, never re-read the same lines more than twice).
It solved `rich_3521`, a task where the previous version re-read the right function four times without
editing. On the 28 short-issue dev tasks it went from 3 to 7 solved; on the leaderboard, adding it to my
v18 config moved 10 → 11 tasks (0.17 → 0.18), inside the noise.

`analysis/issue_length_breakdown.py` reproduces the table.

### 2. Dev scores did not predict the hidden score

About 38% of dev tasks solved versus about 17% on the hidden set. It isn't memorisation: dev tasks created
in 2026 (after the model's training data) still solved at 36%. The likely causes are that all dev tasks come
from two clean, well-known repos (rich, fastapi) while the hidden tasks come from private repos, and that the
dev sandbox (subprocess, network) differs from the grader's (docker, no network). Other teams reported the
same: high local scores with low or even inverted leaderboard results.

I ended up using dev runs only as a *mechanism* check (did the tool work, was the rule followed), not as a
score predictor.

### 3. Noise is larger than most improvements

Identical submissions were reported scoring anywhere from 0.12 to 0.22 on the 58 public tasks. Most single
changes I tried were worth ±1 task, which is invisible in that noise. My three best versions all scored 0.18
public and 0.17 private, so the agent's real level is about 17–18%, and most of the field converged on the
same band.

### 4. A tool-call parser bug in vLLM (Gemma 4)

Gemma sometimes writes tool arguments in a malformed format (an ASCII-quoted key, a key glued to its value),
and the Gemma 4 tool parser silently dropped or corrupted those arguments. A `read_file` call would lose its
`start_line` and quietly read from line 1. I traced it from agent logs down to the parser and wrote a repair.

- Issue: [vllm-project/vllm#71392](https://github.com/vllm-project/vllm/issues/71392)
- PR: [vllm-project/vllm#71397](https://github.com/vllm-project/vllm/pull/71397), which strips ASCII quotes from
  tool argument keys and adds a test (under review)

Inside the competition I worked around it by sending skill arguments through `run_command` as a plain
string (`skill_name is required` errors went from 22 to 1 in a smoke test).

### 5. A tool that worked on dev timed out on the grader

The `wb` skill worked on dev (its `done` check caught a missed second occurrence and rescued `rich_3480`).
Both submissions that shipped it (v24, v25) hit the 12-hour limit; the same prompt without the skill (v26)
finished and scored 0.18. The grader gives no logs. Kaggle also fixed queue timeouts around that time, so
the cause isn't certain, but the lesson stands: anything that changes *how* the agent runs needs its own
test in the real environment.

### 6. What didn't help

- Faster calls by cutting the thinking budget (call time is almost all generated tokens; it barely changed).
- Forcing an early edit (fewer empty patches, same number solved: the guesses became wrong patches).
- The repo's git history for short issues (commit messages like "simplify", "typing").
- A plain-shell "fix the other copy" check before submitting (both versions with it scored lower, 0.17 and 0.12).

---

## Version history (public leaderboard, 58 tasks)

| Version | Change | Public |
| --- | --- | --- |
| first | sample budget (1 min, 10 calls) shipped by mistake | 0.01 |
| v5 | real budget (4.5 min, 24 calls) | 0.15 |
| v7 | thinking 2048 | 0.12 |
| **v10** | 6 core tools, temperature 0, 28 calls / 8 min, thinking 4096 | **0.18** |
| v11, v12 | extra prompt rules | 0.15, 0.15 |
| **v13** | v10 + "edit early" rule | **0.18** |
| v14 | edit fallback by line number | 0.15 |
| v15 | v13 without the placeholder LoRA adapter | 0.17 |
| v18 | 4 tools, 40 calls, 90 s command timeout, budget checks | 0.17 |
| v20-lean | v18 + issue pinned in the system prompt | 0.13 |
| v24, v25 | v18 + `wb` skill + short-issue section | timeout |
| **v26** | v18 + short-issue section (plain grep), 7 min | **0.18** |
| v28 | v13 + short-issue section + twin check | 0.17 |
| v29 | v26 + twin check | 0.12 |
| v27c | v13 + short-issue section, no adapter, 7 min | 0.15 |

Finals: v26 + one of v10/v13 → **0.17 private**.

---

## Lessons

1. **Measure the noise before comparing versions.** Run one config several times first.
2. **Break failures down by what the agent was given,** not only by where it stopped. The short-issue class
   was half of all failures and only showed up that way.
3. **One change per submission,** and test every new mechanism alone in the real environment.
4. **Give every tool a fast, visible failure mode.**
5. **Check runtime against the limit before submitting** (mean and p95 per task × number of tasks;
   `analysis/runtime_budget.py`).
6. **Read public measurements from day one,** even if you don't copy public solutions. The forum had the
   adapter/KV-cache issue and the noise range long before I found them.
7. **Make sure the agent's output can't influence the check that grades it.** The winning entry didn't fix
   bugs; it made the tests report passes (see the 1st-place writeup). Any eval harness for coding agents
   should run its verdict outside the agent's reach.

---

## Rerunning the analysis

```bash
# tasks.jsonl comes from the competition dataset
python3 analysis/issue_length_breakdown.py tasks.jsonl results/dev_v17_84tasks.csv
python3 analysis/runtime_budget.py results/dev_v17_84tasks.csv
python3 analysis/trace_dump.py tasks.jsonl path/to/traces rich_3521
```

Built with AI assistance (Claude) for analysis and code. Licensed under Apache 2.0.
