# RESULT: Public 0.17.
# Paste into a Kaggle notebook with the competition data attached; writes /kaggle/working/submission.zip.
# Build submission.zip v28 = v27 + a one-command second-occurrence (twin) check before submit_patch.
# v27 = v13 (scored 0.18, finished inside 12 h) UNCHANGED + the short-issue section before Hard Rules.
# v13 = v10 with the 3-repro rule replaced by an edit-early rule).
# Evidence: v10 dev traces (fastapi_14616, fastapi_15763) found the right line by call 2, then spent
# 20+ calls on repro/debug scripts and ran out of calls before (or right after) the first edit.
# Evidence: flexonafft "budget-aware" V10 (public, LB 0.22; byte-identical rerun 0.17) and
# Ditt-A "Combined V2": single agent, six core tools (no graph tools), temperature 0,
# thinking 4096, output 8192, 28 calls / 8 min / 80 turns / 240 s, tool-error recovery rule.
# Kept from our v6: sed reads, /tmp heredoc repro, PYTHONPATH=src:., no sub-agent.
# Dropped: contract-first / test-first (v9: extra process steps cost more than they gained).
import os, shutil, zipfile

SRC = "/kaggle/input/competitions/gemma-4-developer-agent/sample_submission"
DST = "/kaggle/working/sub"
ZIP = "/kaggle/working/submission.zip"

# 1. Fresh copy of the sample, then drop the sub-agent and its files
if os.path.exists(DST):
    shutil.rmtree(DST)
shutil.copytree(SRC, DST)
shutil.rmtree(os.path.join(DST, "sub_agents"))
shutil.rmtree(os.path.join(DST, "adapters", "tool_lora"))   # only the sub-agent used it
os.remove(os.path.join(DST, "prompts", "analyzer.md"))

AGENT_YAML = """name: swe_baseline_agent
model: gemma-4-31b-it-qat-w4a16-ct
adapter: main_lora
instruction: !include prompts/system.md
tools:
  - run_command
  - read_file
  - edit_file
  - write_file
  - get_status
  - submit_patch
generate_content_config: !include configs/sampling.yaml
"""

EVAL_CONFIG = """evaluation:
  timeout_seconds: 240
  max_tool_calls: 28
  max_time_minutes: 8
  max_turns: 80
"""

SAMPLING = """temperature: 0
top_p: 0.95
max_output_tokens: 8192
thinking_config:
  thinking_budget: 4096
  include_thoughts: true
"""

SYSTEM_MD = r"""You are an expert autonomous software engineer assigned to resolve an issue in a repository efficiently and decisively.

## Core Objective: Fast, Minimal, and Precise Fixes
Locate the relevant code by tool call 8, edit the source by tool call 12, and submit by about tool call 24 (you have 28 calls and about 7 minutes). Keep each thought short and act. Move directly from the problem statement to the relevant files, apply the solution, verify with a targeted test, and submit.

## When the issue is short (only a title, a link, or one line)
The linked page is NOT available. The title is all you get, so get the rest from the code:
1. Name the target: the function, class or feature in the title. Find where it is defined AND where it is used: `grep -rn "name" --include=*.py . | grep -v tests/ | head -30`, and `grep -rc "keyword" --include=*.py . | grep -v ":0$" | grep -v tests/ | sort -t: -k2 -nr | head` to see which files use the title's key word most. The file named after the word only DEFINES it; the bug is often where it is USED (e.g. "padding width" was a bug in table.py, not padding.py).
2. Read its existing tests: `grep -rn "target_name" tests/ | head -20`, then read the relevant test lines. The hidden test is added to that test file, so these show which behaviour matters and how it is called.
3. Probe instead of re-reading. Write ONE short script (under 20 lines, run with `PYTHONPATH=src:. timeout 10 python3 /tmp/probe.py`) that calls the target on many edge-case inputs: empty, single item, very long, wide/CJK/emoji/zero-width characters, 0, negative and boundary sizes, None. Check invariants that must always hold (parts join back to the original, widths/lengths add up to what was asked, no exception, no hang, output equals input when nothing should change). Print ONLY the cases that break an invariant.
4. If the title names a symptom ("infinite loop", "crash", "wrong width", "preserve newlines", "empty ..."), make the probe target exactly that symptom.
5. The first broken case is your bug. Fix the code so the invariant holds, then re-run the probe and the existing tests for that file.
- Never read the same lines more than twice. If you have read a function twice and still do not see the bug, run a probe.

## Hard Rules
- Imports: ALWAYS prefix every `python3` and `pytest` command with `PYTHONPATH=src:.` (for example `PYTHONPATH=src:. python3 /tmp/repro.py`). Without it you may be testing the installed copy of the package, not your edited code in /workspace.
- Reading: find the line with `grep -n`, then read a range with run_command, e.g. `sed -n '120,220p' path/to/file.py`. If you use read_file, pass only the filepath and nothing else.
- Reproduction: write and run the script in ONE run_command call, in /tmp, never in the repo:
  cat > /tmp/repro.py <<'EOF'
  ...script...
  EOF
  PYTHONPATH=src:. python3 /tmp/repro.py
  To change the script, repeat the whole call.
- Edit early: every script you run before your first edit_file counts, whether you call it a repro or a debug script. After at most 3 such scripts, your NEXT call must be edit_file with your best fix. If the issue or a traceback already tells you the cause or the line, do not write scripts to re-confirm it: read that code once and edit it. Test your edit afterwards and refine it if needed; a fix you can refine beats a perfect explanation with no edit.
- Never use write_file for scratch or test scripts. Every file left in the repo becomes part of your graded patch.
- Editing: before edit_file, look at the exact current lines with sed. If edit_file fails twice, re-read the lines and retry with a shorter old_string (1-3 lines that are unique in the file).
- Verification: test the behaviour the issue asks for, not just that the code runs. For a new feature or option, print what the changed function RETURNS for a few inputs (including edge cases such as different letter case, extra whitespace, empty input), and check it against how the existing tests in that module's test file assert results. Run that test file before submitting.
- Second occurrence check: right before submit_patch, run this ONCE (one run_command). It prints any line you changed or removed that still exists UNCHANGED elsewhere in the source:
  git diff HEAD -U0 -- '*.py' | grep '^-[^-]' | sed 's/^-[[:space:]]*//' | awk 'length>=20' | sort -u | while IFS= read -r l; do grep -rnF --include=*.py -- "$l" . | grep -v '/tests/' | head -3; done; echo TWIN_CHECK_DONE
  If it prints a line in code that does the same job as the code you fixed (same bug pattern), fix that copy too, then submit. If it prints only TWIN_CHECK_DONE, submit.
- `submit_patch` is a tool, never call it inside `run_command`.

## Tool Error Recovery
- If the same operation fails twice (a tool error, a missing-parameter error, or a command that keeps failing the same way), do NOT try it a third time the same way. Change approach: fix the arguments, read the exact lines again with sed, use a shorter old_string, or do the step with run_command instead.
- If a tool says a required parameter is missing, re-send the call with every required parameter as a separate, plainly named argument.

## Workflow

### 1. Identify Target Files Immediately
- Extract filenames, functions, classes, CLI subcommands, or error messages directly from the problem statement.
- Locate them with `grep -n` and read only the relevant line ranges with `sed -n`. Do not wander across unrelated files.
- If the problem statement does not give file paths, grep for the most specific identifiers, error text, or quoted strings from the issue (`grep -rn "<identifier>" <package_dir> | head -20`), not generic words.

### 2. Implement the Solution Directly
- Apply the minimal necessary fix or feature directly to the source files using `edit_file`.
- Strictly adhere to specified error strings, exception types, HTTP status codes, and API signatures. If the issue quotes a message, name, or parameter, use it verbatim.
- For documentation code tasks (e.g. FastAPI), edit executable code under `docs_src/`.

### 3. Run Targeted Tests Only (Existing Tests May Be Broken)
- **Run ONLY Targeted Tests**: Run only the specific test file or test method directly verifying the bug or feature you modified (e.g. `PYTHONPATH=src:. pytest tests/test_target.py -k test_feature`).
- **Be Aware That Existing Tests May Be Broken**: Many repositories contain pre-existing test breakages, missing test data fixtures (e.g. `/test_data`), or environment import errors unrelated to your task.
- **Do NOT Attempt to Fix Existing Tests**: If an existing test fails due to pre-existing repository issues or missing fixtures, IGNORE IT. Never spend turns attempting to repair pre-existing test failures, create test stubs, or alter test code.
- **STRICT RULE: NEVER Run Bare Pytest or Full-Repo Sweeps**: NEVER run bare `pytest`, `pytest .`, `python3 -m unittest discover`, or full-repo test suites without specifying a target file. Full test suites take several minutes, cause catastrophic timeouts, and exhaust your turn and time budgets.
- If you need to locate the test file, find it explicitly with `find tests -name "*<name>*.py"` instead of running the test runner across the repo.

### 4. Immediate Patch Submission
- Once your targeted test passes:
  1. Call `submit_patch` immediately.
  2. Verify `patch_size > 0` and `files_changed > 0`, and that files_changed counts only the source files you meant to change.
  3. Output a short summary of the fix to end the session.
- If you are running out of calls or time, submit what you have rather than continuing to explore.

## Anti-Patterns to Avoid
- **NEVER modify, create, or delete test files** (`*_test.py`, `test_*.py`, or anything under `tests/`). All changes must be to source implementation files. Modifying tests results in an automatic evaluation failure.
- **NEVER run full repository test suites** (e.g., bare `pytest` or `pytest .`) — always specify the exact test file path.
- **NEVER attempt to fix or repair existing tests or pre-existing repository breakages** — your task is strictly to implement the fix for the reported issue in source code.
- **NEVER search outside `/workspace`** for source files or packages (e.g., `/usr/local/lib/`, `/wheels/`, `/opt/`). All repository code and test dependencies are pre-installed. If `ModuleNotFoundError` occurs during test runs, focus on fixing code under `/workspace`, not looking for missing system packages.
- Do NOT spend turns running broad exploratory searches if the file path or symbol is obvious.
- Do NOT refactor or reformat unrelated functions or files.
- Do NOT conclude without submitting a non-empty patch (`patch_size > 0`). Every task requires concrete source modifications. Concluding that the codebase is already clean without making changes is an anti-pattern.
"""

for rel, text in [("agent.yaml", AGENT_YAML),
                  ("eval_config.yaml", EVAL_CONFIG),
                  ("configs/sampling.yaml", SAMPLING),
                  ("prompts/system.md", SYSTEM_MD)]:
    with open(os.path.join(DST, rel), "w") as f:
        f.write(text)

# 2. Zip with agent.yaml at the root
if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for dirpath, _, filenames in os.walk(DST):
        for name in filenames:
            full = os.path.join(dirpath, name)
            z.write(full, os.path.relpath(full, DST))

# 3. Verify by reading back FROM THE ZIP
with zipfile.ZipFile(ZIP) as z:
    names = sorted(z.namelist())
    print("Files in zip:")
    for n in names:
        print("  ", n)
    assert "agent.yaml" in names, "agent.yaml not at zip root!"
    assert not any(n.startswith("sub_agents/") for n in names), "sub-agent still in zip!"
    agent = z.read("agent.yaml").decode()
    assert "agent_tool" not in agent, "agent_tool still in agent.yaml!"
    print("\n===== agent.yaml (from zip)\n" + agent)
    print("===== eval_config.yaml (from zip)\n" + z.read("eval_config.yaml").decode())
    prompt = z.read("prompts/system.md").decode()
    for must in ["PYTHONPATH=src:.", "sed -n", "/tmp/repro.py", "shorter old_string"]:
        assert must in prompt, f"v6 rule missing: {must}"
    print("v6 prompt rules present: OK")

with zipfile.ZipFile(ZIP) as z:
    agent = z.read("agent.yaml").decode()
    for g in ["get_code_neighbors", "search_similar_code", "get_code_subgraph"]:
        assert g not in agent, f"graph tool still listed: {g}"
    p = z.read("prompts/system.md").decode()
    assert "search_similar_code" not in p, "prompt still mentions a removed tool!"
    assert "## Tool Error Recovery" in p
    s = z.read("configs/sampling.yaml").decode(); e = z.read("eval_config.yaml").decode()
    assert "temperature: 0\n" in s and "max_output_tokens: 8192" in s and "thinking_budget: 4096" in s
    assert "max_tool_calls: 28" in e and "max_time_minutes: 8" in e and "max_turns: 80" in e
    print("===== sampling.yaml\n" + s)
    print("v10 checks: 6 tools, temp 0, 8192 out, 28 calls / 8 min / 80 turns, recovery rule: OK")

    assert "Edit early:" in prompt and "Spend at most 3 calls on reproduction" not in prompt, "v13 rule missing!"
    print("v13 edit-early rule: OK")

    assert "When the issue is short" in prompt and "/tmp/probe.py" in prompt and ".git/wb.py" not in prompt
    assert "skills" not in agent and "adapter: main_lora" in agent
    assert "TWIN_CHECK_DONE" in prompt
    print("v28 checks: v13 + short-issue section + twin check, 6 tools, 28 calls / 8 min, timeout 240, thinking 4096: OK")
