# Gemma 4 SWE Agent

An autonomous software-engineering agent for Kaggle's
[Google – The Gemma 4 Developer Agent Competition](https://www.kaggle.com/competitions/gemma-4-developer-agent):
given a GitHub issue and a repository, it locates the bug, edits the code and submits a patch that is graded by
hidden tests. Built on Gemma 4 31B (4-bit) with the `swegemma` harness (Google ADK) on 4× L4.

**Result:** private score 0.17 · rank 1,197 of 7,238 teams (top 17%)

## Upstream fix: vLLM Gemma 4 tool parser

While debugging the agent, I found that vLLM's Gemma 4 tool parser silently dropped or corrupted tool-call
arguments when the model emitted a malformed key (e.g. `start_line": 400`). A `read_file` call would lose
`start_line` and quietly read from line 1.

- **PR:** [vllm-project/vllm#71397](https://github.com/vllm-project/vllm/pull/71397): strip ASCII quotes from tool argument keys, with a regression test
- **Issue:** [vllm-project/vllm#71392](https://github.com/vllm-project/vllm/issues/71392)
- Community-verified (parser suite passes; the new test fails on `main`). The same bug in vLLM's Rust frontend
  is being fixed in [#71437](https://github.com/vllm-project/vllm/pull/71437).

## Key findings

- **Missing context, not missing skill.** About a third of tasks are one-line PR titles (`Fixes #1234`) whose bug
  report lives on a page the agent can't open. They solve at 11%, against ~55% for detailed issues.
- **Local evaluation didn't predict the hidden score** (~38% locally vs ~17% hidden). Not memorisation:
  tasks newer than the model's training data still solve at 36%.
- **Noise exceeds most improvements.** Identical submissions vary by ±3 tasks out of 58; most single changes
  were worth about one.
- **Dev and production environments differ.** A tool that worked in the dev sandbox timed out on the grader;
  the same prompt without it finished and scored 0.18.

## Repository

| Path | Contents |
| --- | --- |
| `submissions/` | Build scripts for each version; the score is in each file's header. Best: `v10`, `v13`, `v26` (0.18 public). |
| `skill/wb/` | Workbench skill: usage-ranked code search, line viewer, and pre-submit checks (compile/import, scratch-file cleanup, missed second occurrence). |
| `analysis/` | Scripts for the findings above: solve rate by issue length, trace viewer, runtime budget. |
| `results/` | Per-task results from local evaluation runs. |

## Usage

```bash
# tasks.jsonl comes from the competition dataset (not included)
python3 analysis/issue_length_breakdown.py tasks.jsonl results/dev_v17_84tasks.csv
python3 analysis/runtime_budget.py results/dev_v17_84tasks.csv
python3 analysis/trace_dump.py tasks.jsonl path/to/traces rich_3521
```

To build a submission, paste a file from `submissions/` into a Kaggle notebook with the competition data
attached; it writes `/kaggle/working/submission.zip`.

## License

Apache 2.0. Built with AI assistance (Claude).
