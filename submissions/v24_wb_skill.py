# RESULT: Hit the 12-hour limit on the grader (no score). Kept for the wb skill integration.
# Paste into a Kaggle notebook with the competition data attached; writes /kaggle/working/submission.zip.
# ===================== v24: build cell (eval notebook cell 2, or CPU packaging notebook) =====================
# Build submission.zip v24 (= v22b + 'When the issue is short' section [probe invariants, read existing tests, search beyond the obvious file]; v22b = v18-generic + wb workbench ONLY: v22 minus v20-lean's pinned issue and docstring rule. Control for v20-lean scoring 0.13; v22 = v21 + wb runs via run_command after first skill call; v21 = v20-lean + 'wb' skill [find/show/done, done flags missed twin occurrences]
#   + command timeout 90 -> 20 s: 0 of 3193 legit commands in 4 runs took >10 s; only hangs did, at 90 s each).
# v20-lean = v18-generic + two changes that do not depend on the model obeying a rule:
#  1. docstring edits via the python fallback (v19 traces: edit_file argument drops 9 -> 0)
#  2. issue pinned in the system instruction via {problem_description}/{hints?} (never compacted)
# Evidence (v17 traces, 84 tasks):
#  - 96% of task time is model generation (~10 s/call), tools ~0.4 s/call -> thinking 4096 -> 2048 (v7 evidence).
#  - 2 tasks lost 240 s each to hanging commands -> timeout_seconds 240 -> 90.
#  - 4 tasks made their first edit after the 40-call budget ran out -> Budget Checks via get_status.
#  - read_file arg mangling still live (10 errors, 4 tasks) -> read_file removed (sed only).
#  - write_file /tmp rejected (7 tasks) -> write_file removed (heredocs only).
#  - grep exit 1 treated as failure (127 calls), model searched non-existent src/ (12 errors),
#    edit_file failures (21, 9 tasks with no successful edit) -> prompt lines.
import glob as _g, os as _os
_COMP = '/kaggle/input/competitions/gemma-4-developer-agent'
_SS = [p for p in [_COMP + '/sample_submission'] if _os.path.isdir(p)] \
      or _g.glob('/kaggle/input/**/sample_submission', recursive=True)
assert _SS, 'sample_submission not found: add the competition data as Input.'
import os, shutil, zipfile

SRC = _SS[0]
DST = "/kaggle/working/sub"
ZIP = "/kaggle/working/submission.zip"

if os.path.exists(DST):
    shutil.rmtree(DST)
shutil.copytree(SRC, DST)
shutil.rmtree(os.path.join(DST, "sub_agents"))
shutil.rmtree(os.path.join(DST, "adapters"))
os.remove(os.path.join(DST, "prompts", "analyzer.md"))

AGENT_YAML = """name: swe_baseline_agent
model: gemma-4-31b-it-qat-w4a16-ct
instruction: !include prompts/system.md
tools:
  - run_command
  - edit_file
  - get_status
  - submit_patch
skills:
  - skills/wb
generate_content_config: !include configs/sampling.yaml
"""

EVAL_CONFIG = """evaluation:
  timeout_seconds: 20
  max_tool_calls: 40
  max_time_minutes: 8
  max_turns: 80
"""

SAMPLING = """temperature: 0
top_p: 0.95
max_output_tokens: 8192
thinking_config:
  thinking_budget: 2048
  include_thoughts: true
"""

SYSTEM_MD = r"""You are an expert autonomous software engineer assigned to resolve an issue in a repository efficiently and decisively.

## Core Objective: Fast, Minimal, and Precise Fixes
Locate the relevant code by tool call 8, edit the source by tool call 12, and submit by about tool call 36 (you have 40 calls and about 7 minutes). Keep each thought short and act. Move directly from the problem statement to the relevant files, apply the solution, verify with a targeted test, and submit.

## Your Tools
You have exactly four tools: run_command, edit_file, get_status, submit_patch. They are tools, never shell commands: do not type `get_status`, `submit_patch` or `read_file` inside run_command.

## Budget Checks (mandatory)
- Call `get_status` at about tool call 20 and again at about tool call 30. It reports tool calls remaining and time remaining.
- If 12 or fewer tool calls remain, OR under 3 minutes remain, and you have not edited any source file yet: your NEXT call must be edit_file with your best fix. An imperfect edit can still pass; no edit always fails.
- If 3 or fewer tool calls remain, OR under 1 minute remains: call submit_patch immediately.

## Workbench skill "wb" (use it)
- Call load_skill with skill_name wb once at the start (it is free).
- Make exactly ONE run_skill_script call: skill_name wb, file_path w.py, args find = "name1|name2|error text" (exact identifiers, error messages and quoted strings from the issue). It prints results AND installs the workbench as `.git/wb.py`.
- From then on NEVER call run_skill_script again. Use run_command, which is more reliable:
  - locate code: `python3 .git/wb.py --find "name1|name2|error text"` (short output, never silently cut; prefer this over long grep chains)
  - read code: `python3 .git/wb.py --show "path/to/file.py:120-200"`
  - right before submit_patch: `python3 .git/wb.py --done 1`. It compiles and imports your changed files, removes scratch files, and flags debug prints, test-only edits, an empty patch, and code you changed that still exists unchanged elsewhere (a missed second occurrence). If it prints FIX FIRST, fix those items and run done again, then submit.
- If run_skill_script ever answers "Argument 'skill_name' is required", do not retry it: if `.git/wb.py` exists use run_command as above, otherwise continue with grep/sed.
- If the issue mentions a commit hash or says it reverts a change, run `git show <hash>` once.
- Commands are killed after 20 seconds. Any script that could loop forever (the bug itself may be an infinite loop) must be run as `PYTHONPATH=src:. timeout 10 python3 ...` (PYTHONPATH first, then timeout; `timeout 10 PYTHONPATH=...` fails).

## When the issue is short (only a title, a link, or one line)
The linked page is NOT available. The title is all you get, so get the rest from the code:
1. Name the target: the function, class or feature in the title. Locate it with `python3 .git/wb.py --find "..."`. Also check every other file where the title's key word appears (e.g. "padding" also appears as pad_left/pad_right in table.py): the fix is often NOT in the file named after the word.
2. Read its existing tests: `grep -rn "target_name" tests/ | head -20`, then show the relevant test lines. The hidden test is added to that test file, so these show which behaviour matters and how it is called.
3. Probe instead of re-reading. Write ONE short script (under 20 lines, run with `PYTHONPATH=src:. timeout 10 python3 /tmp/probe.py`) that calls the target on many edge-case inputs: empty, single item, very long, wide/CJK/emoji/zero-width characters, 0, negative and boundary sizes, None. Check invariants that must always hold (parts join back to the original, widths/lengths add up to what was asked, no exception, no hang, output equals input when nothing should change). Print ONLY the cases that break an invariant.
4. If the title names a symptom ("infinite loop", "crash", "wrong width", "preserve newlines", "empty ..."), make the probe target exactly that symptom.
5. The first broken case is your bug. Fix the code so the invariant holds, then re-run the probe and the existing tests for that file.
- Never read the same lines more than twice. If you have read a function twice and still do not see the bug, run a probe.

## Hard Rules
- Repository layout: run `ls` once at the start to see where the package lives (repo root or `src/`). Only search and read under directories that actually exist.
- Imports: ALWAYS prefix every `python3` and `pytest` command with `PYTHONPATH=src:.` (for example `PYTHONPATH=src:. python3 /tmp/repro.py`). This makes sure the edited code in /workspace is imported, whether the package is at the root or under `src/`.
- Searching: `grep` exiting with code 1 just means NO MATCH, not an error. Do not repeat the same search; try a different, more specific identifier from the issue.
- Reading: find the line with `grep -n`, then read a range with run_command, e.g. `sed -n '120,220p' path/to/file.py`.
- Reproduction and scratch files: write and run scripts in ONE run_command call, in /tmp, never in the repo:
  cat > /tmp/repro.py <<'EOF'
  ...script...
  EOF
  PYTHONPATH=src:. python3 /tmp/repro.py
  To change the script, repeat the whole call. Wrap scripts that might hang (infinite loops, waiting for input) as `timeout 30 python3 ...`, and never run interactive commands.
- Edit early: every script you run before your first edit_file counts, whether you call it a repro or a debug script. After at most 3 such scripts, your NEXT call must be edit_file with your best fix. If the issue or a traceback already tells you the cause or the line, do not write scripts to re-confirm it: read that code once and edit it. Test your edit afterwards and refine it if needed; a fix you can refine beats a perfect explanation with no edit.
- Editing: before edit_file, look at the exact current lines with sed. Never put a triple-quoted docstring (three double-quote characters) inside old_string; anchor on a nearby unique code line instead. If old_string matches several places, add surrounding lines until it is unique.
- If edit_file fails twice on the same change, do the edit with run_command instead:
  python3 - <<'EOF'
  p = "path/to/file.py"; s = open(p).read()
  old = '''exact old lines'''; new = '''new lines'''
  assert s.count(old) == 1, s.count(old)
  open(p, "w").write(s.replace(old, new, 1)); print("EDITED")
  EOF
- After EVERY edit, check the code still loads, in one run_command: `PYTHONPATH=src:. python3 -m py_compile <edited_file> && PYTHONPATH=src:. python3 -c "import <its_module>"`. If that fails, fix it before anything else; never submit code that does not import.
- Test exit codes: never pipe pytest into tail or head (that hides failures). Use: `PYTHONPATH=src:. timeout 60 pytest tests/test_x.py -q > /tmp/t.log 2>&1; echo "PYTEST_EXIT=$?"; tail -15 /tmp/t.log`.
- Changed behaviour: if the issue asks for new or changed behaviour, an existing test that asserts the OLD behaviour is expected to fail after your fix. Do not revert or weaken your fix to make it pass.
- Verification: test the behaviour the issue asks for, not just that the code runs. For a new feature or option, print what the changed function RETURNS for a few inputs (including edge cases such as different letter case, extra whitespace, empty input), and check it against how the existing tests in that module's test file assert results. Run that test file before submitting.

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
- Run only the specific test file or test method directly verifying the bug or feature you modified (e.g. `PYTHONPATH=src:. timeout 60 pytest tests/test_target.py -k test_feature`).
- Many repositories contain pre-existing test breakages or missing fixtures unrelated to your task. Ignore them; never repair existing tests.
- NEVER run bare `pytest`, `pytest .`, or full-repo test suites. Find the test file with `find tests -name "*<name>*.py"`.

### 4. Immediate Patch Submission
- Once your targeted test passes:
  1. Call `submit_patch` immediately.
  2. Verify `patch_size > 0` and `files_changed > 0`, and that files_changed counts only the source files you meant to change.
  3. Output a short summary of the fix to end the session.
- If you are running out of calls or time, submit what you have rather than continuing to explore.

## Anti-Patterns to Avoid
- NEVER modify, create, or delete test files (`*_test.py`, `test_*.py`, or anything under `tests/`). All changes must be to source implementation files.
- NEVER search outside `/workspace` for source files or packages (e.g. `/usr/local/lib/`, `/wheels/`, `/opt/`).
- Do NOT refactor or reformat unrelated functions or files.
- Do NOT conclude without submitting a non-empty patch (`patch_size > 0`). Every task requires concrete source modifications.
"""

# 1b. The wb skill (folder name must equal the SKILL.md frontmatter name)
SKILL_MD = '---\nname: wb\ndescription: Workbench for this repository. find ranks the files and lines most related to the issue with short output that is never silently cut; show prints a numbered line range; done runs the final pre-submit checks on your patch.\n---\nFIRST call only: run_skill_script with skill_name "wb", file_path "w.py", args {"find": "name1|name2"}. That call also installs the workbench as .git/wb.py.\n\nAfter that, ALWAYS use run_command (plain string, no nested arguments):\n\n- `python3 .git/wb.py --find "name1|name2|error text"`: ranks source files by how many of the terms they contain and prints the best matching lines. Use exact names, error text and quoted strings from the issue.\n- `python3 .git/wb.py --show "path/to/file.py:120-200"`: prints numbered lines (max 120 per call).\n- `python3 .git/wb.py --done 1`: run right before submit_patch. Shows the diff summary, compiles and imports every changed file, removes obvious scratch files at the repo root, and flags debug prints, lines you changed that still exist unchanged elsewhere (a missed second occurrence), protected files (tests, conftest.py, pyproject.toml, setup.cfg are NOT graded) and an empty patch. If it prints FIX FIRST, fix those items and run done again.\n'
import base64 as _b64
W_PY = _b64.b64decode(
    "IiIid2Igd29ya2JlbmNoOiBmaW5kIC8gc2hvdyAvIGRvbmUuIE91dHB1dCBpcyBrZXB0IHNob3J0"
    "IGFuZCBuZXZlciBjdXQgc2lsZW50bHkuIiIiCmltcG9ydCBhcmdwYXJzZSwgaW5zcGVjdCwgb3Ms"
    "IHJlLCBzdWJwcm9jZXNzLCBzeXMKCk1BWF9PVVQgPSAzODAwClNLSVBfRElSUyA9IHsnLmdpdCcs"
    "ICdfX3B5Y2FjaGVfXycsICdidWlsZCcsICdkaXN0JywgJy50b3gnLCAnLnZlbnYnLCAndmVudics"
    "ICdub2RlX21vZHVsZXMnLCAnLm15cHlfY2FjaGUnLCAnLnB5dGVzdF9jYWNoZSd9CgoKZGVmIHdv"
    "cmtzcGFjZSgpOgogICAgZm9yIGZyIGluIGluc3BlY3Quc3RhY2soKToKICAgICAgICBjd2QgPSBm"
    "ci5mcmFtZS5mX2xvY2Fscy5nZXQoJ19vcmlnX2N3ZCcpCiAgICAgICAgaWYgaXNpbnN0YW5jZShj"
    "d2QsIHN0cikgYW5kIG9zLnBhdGguaXNkaXIoY3dkKToKICAgICAgICAgICAgcmV0dXJuIGN3ZAog"
    "ICAgZm9yIGNhbmQgaW4gKG9zLmdldGN3ZCgpLCBvcy5lbnZpcm9uLmdldCgnU1dFX1dPUktTUEFD"
    "RScpLCAnL3dvcmtzcGFjZScsIG9zLmVudmlyb24uZ2V0KCdQV0QnKSk6CiAgICAgICAgaWYgY2Fu"
    "ZCBhbmQgb3MucGF0aC5pc2Rpcihvcy5wYXRoLmpvaW4oY2FuZCwgJy5naXQnKSk6CiAgICAgICAg"
    "ICAgIHJldHVybiBjYW5kCiAgICByZXR1cm4gJy93b3Jrc3BhY2UnCgoKV1MgPSB3b3Jrc3BhY2Uo"
    "KQpfb3V0ID0gW10KCgpkZWYgZW1pdChzPScnKToKICAgIF9vdXQuYXBwZW5kKHMpCgoKZGVmIGZs"
    "dXNoKCk6CiAgICB0ZXh0ID0gJ1xuJy5qb2luKF9vdXQpCiAgICBpZiBsZW4odGV4dCkgPiBNQVhf"
    "T1VUOgogICAgICAgIHRleHQgPSB0ZXh0WzpNQVhfT1VUXSArICdcblt3Yjogb3V0cHV0IHNob3J0"
    "ZW5lZCBhdCAlZCBjaGFyczsgbmFycm93IHlvdXIgcXVlcnldJyAlIE1BWF9PVVQKICAgIHByaW50"
    "KHRleHQpCgoKZGVmIHNoKGNtZCwgdGltZW91dD00MCk6CiAgICByID0gc3VicHJvY2Vzcy5ydW4o"
    "Y21kLCBzaGVsbD1UcnVlLCBjd2Q9V1MsIGNhcHR1cmVfb3V0cHV0PVRydWUsIHRleHQ9VHJ1ZSwg"
    "dGltZW91dD10aW1lb3V0KQogICAgcmV0dXJuIHIucmV0dXJuY29kZSwgci5zdGRvdXQsIHIuc3Rk"
    "ZXJyCgoKZGVmIGlzX3Rlc3RfcGF0aChwKToKICAgIHBhcnRzID0gcC5sb3dlcigpLnNwbGl0KCcv"
    "JykKICAgIG5hbWUgPSBwYXJ0c1stMV0KICAgIHJldHVybiAoYW55KHggaW4gKCd0ZXN0cycsICd0"
    "ZXN0JywgJ3Rlc3RpbmcnKSBmb3IgeCBpbiBwYXJ0c1s6LTFdKQogICAgICAgICAgICBvciBuYW1l"
    "LnN0YXJ0c3dpdGgoJ3Rlc3RfJykgb3IgbmFtZS5lbmRzd2l0aCgnX3Rlc3QucHknKSBvciBuYW1l"
    "ID09ICdjb25mdGVzdC5weScpCgoKZGVmIHB5X2ZpbGVzKCk6CiAgICBmb3Igcm9vdCwgZGlycywg"
    "ZmlsZXMgaW4gb3Mud2FsayhXUyk6CiAgICAgICAgZGlyc1s6XSA9IFtkIGZvciBkIGluIGRpcnMg"
    "aWYgZCBub3QgaW4gU0tJUF9ESVJTIGFuZCBub3QgZC5zdGFydHN3aXRoKCcuJyldCiAgICAgICAg"
    "Zm9yIGYgaW4gZmlsZXM6CiAgICAgICAgICAgIGlmIGYuZW5kc3dpdGgoJy5weScpIGFuZCBub3Qg"
    "Zi5zdGFydHN3aXRoKCcuYWRrX2V4ZWNfJyk6CiAgICAgICAgICAgICAgICBmdWxsID0gb3MucGF0"
    "aC5qb2luKHJvb3QsIGYpCiAgICAgICAgICAgICAgICB5aWVsZCBvcy5wYXRoLnJlbHBhdGgoZnVs"
    "bCwgV1MpCgoKZGVmIGNtZF9maW5kKHEpOgogICAgc2VwID0gcidbfFxuXScgaWYgJ3wnIGluIHEg"
    "ZWxzZSByJ1ssXG5dJwogICAgdGVybXMgPSBbdC5zdHJpcCgpIGZvciB0IGluIHJlLnNwbGl0KHNl"
    "cCwgcSkgaWYgdC5zdHJpcCgpXQogICAgaWYgbm90IHRlcm1zOgogICAgICAgIGVtaXQoJ3diIGZp"
    "bmQ6IGdpdmUgaWRlbnRpZmllcnMgc2VwYXJhdGVkIGJ5IHwnKTsgcmV0dXJuCiAgICBzY29yZXMg"
    "PSBbXQogICAgZm9yIHJlbCBpbiBweV9maWxlcygpOgogICAgICAgIHRyeToKICAgICAgICAgICAg"
    "bGluZXMgPSBvcGVuKG9zLnBhdGguam9pbihXUywgcmVsKSwgZXJyb3JzPSdyZXBsYWNlJykucmVh"
    "ZCgpLnNwbGl0bGluZXMoKQogICAgICAgIGV4Y2VwdCBPU0Vycm9yOgogICAgICAgICAgICBjb250"
    "aW51ZQogICAgICAgIGhpdHMgPSB7fQogICAgICAgIGZvciBpLCBsaW5lIGluIGVudW1lcmF0ZShs"
    "aW5lcywgMSk6CiAgICAgICAgICAgIGZvciB0IGluIHRlcm1zOgogICAgICAgICAgICAgICAgaWYg"
    "dCBpbiBsaW5lOgogICAgICAgICAgICAgICAgICAgIGhpdHMuc2V0ZGVmYXVsdCh0LCBbXSkuYXBw"
    "ZW5kKGkpCiAgICAgICAgaWYgbm90IGhpdHM6CiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAg"
    "ZGlzdGluY3QgPSBsZW4oaGl0cykKICAgICAgICBkZWZzID0gc3VtKDEgZm9yIHQgaW4gaGl0cyBm"
    "b3IgaSBpbiBoaXRzW3RdCiAgICAgICAgICAgICAgICAgICBpZiByZS5tYXRjaChyJ1xzKihkZWZ8"
    "Y2xhc3N8YXN5bmMgZGVmKVxzKycgKyByZS5lc2NhcGUodCkgKyByJ1xiJywgbGluZXNbaSAtIDFd"
    "KSkKICAgICAgICBzY29yZSA9IGRpc3RpbmN0ICogMTAgKyBkZWZzICogNSArIG1pbihzdW0obGVu"
    "KHYpIGZvciB2IGluIGhpdHMudmFsdWVzKCkpLCAyMCkgKiAwLjEKICAgICAgICBpZiBpc190ZXN0"
    "X3BhdGgocmVsKToKICAgICAgICAgICAgc2NvcmUgKj0gMC40CiAgICAgICAgc2NvcmVzLmFwcGVu"
    "ZCgoc2NvcmUsIHJlbCwgaGl0cywgbGluZXMpKQogICAgaWYgbm90IHNjb3JlczoKICAgICAgICBl"
    "bWl0KCd3YiBmaW5kOiBubyBmaWxlIGNvbnRhaW5zIGFueSBvZjogJXMuIFRyeSBvdGhlciBpZGVu"
    "dGlmaWVycyBmcm9tIHRoZSBpc3N1ZS4nICUgJywgJy5qb2luKHRlcm1zKSk7IHJldHVybgogICAg"
    "c2NvcmVzLnNvcnQoa2V5PWxhbWJkYSB4OiAteFswXSkKICAgIGVtaXQoJ3diIGZpbmQ6ICVkIGZp"
    "bGVzIG1hdGNoZWQ7IHRvcCAlZCAodGVybXMgZm91bmQgLyB0b3RhbCAlZCk6JyAlIChsZW4oc2Nv"
    "cmVzKSwgbWluKDgsIGxlbihzY29yZXMpKSwgbGVuKHRlcm1zKSkpCiAgICBmb3Igc2NvcmUsIHJl"
    "bCwgaGl0cywgbGluZXMgaW4gc2NvcmVzWzo4XToKICAgICAgICB0YWcgPSAnIFt0ZXN0IGZpbGVd"
    "JyBpZiBpc190ZXN0X3BhdGgocmVsKSBlbHNlICcnCiAgICAgICAgZW1pdCgnJXMgICglZC8lZCB0"
    "ZXJtcyklcycgJSAocmVsLCBsZW4oaGl0cyksIGxlbih0ZXJtcyksIHRhZykpCiAgICAgICAgc2Vl"
    "biA9IFtdCiAgICAgICAgZm9yIHQgaW4gaGl0czoKICAgICAgICAgICAgZm9yIGkgaW4gaGl0c1t0"
    "XVs6Ml06CiAgICAgICAgICAgICAgICBpZiBpIG5vdCBpbiBzZWVuOgogICAgICAgICAgICAgICAg"
    "ICAgIHNlZW4uYXBwZW5kKGkpCiAgICAgICAgZm9yIGkgaW4gc29ydGVkKHNlZW4pWzozXToKICAg"
    "ICAgICAgICAgZW1pdCgnICAgICVkOiAlcycgJSAoaSwgbGluZXNbaSAtIDFdLnN0cmlwKClbOjE0"
    "MF0pKQogICAgZW1pdCgnTmV4dDogd2Igc2hvdyAiPGZpbGU+OjxzdGFydD4tPGVuZD4iIGFyb3Vu"
    "ZCB0aGUgYmVzdCBsaW5lLicpCgoKZGVmIGNtZF9zaG93KHNwZWMpOgogICAgbSA9IHJlLm1hdGNo"
    "KHInKC4rPyk6KFxkKyktKFxkKykkJywgc3BlYy5zdHJpcCgpKQogICAgaWYgbm90IG06CiAgICAg"
    "ICAgZW1pdCgnd2Igc2hvdzogdXNlICJwYXRoL3RvL2ZpbGUucHk6U1RBUlQtRU5EIicpOyByZXR1"
    "cm4KICAgIHJlbCwgYSwgYiA9IG0uZ3JvdXAoMSksIGludChtLmdyb3VwKDIpKSwgaW50KG0uZ3Jv"
    "dXAoMykpCiAgICBwYXRoID0gcmVsIGlmIG9zLnBhdGguaXNhYnMocmVsKSBlbHNlIG9zLnBhdGgu"
    "am9pbihXUywgcmVsKQogICAgaWYgbm90IG9zLnBhdGguaXNmaWxlKHBhdGgpOgogICAgICAgIGVt"
    "aXQoJ3diIHNob3c6IG5vIHN1Y2ggZmlsZSAlcycgJSByZWwpOyByZXR1cm4KICAgIGxpbmVzID0g"
    "b3BlbihwYXRoLCBlcnJvcnM9J3JlcGxhY2UnKS5yZWFkKCkuc3BsaXRsaW5lcygpCiAgICBhID0g"
    "bWF4KDEsIGEpOyBiID0gbWluKGxlbihsaW5lcyksIGIsIGEgKyAxMTkpCiAgICBlbWl0KCclcyBs"
    "aW5lcyAlZC0lZCBvZiAlZCcgJSAocmVsLCBhLCBiLCBsZW4obGluZXMpKSkKICAgIGZvciBpIGlu"
    "IHJhbmdlKGEsIGIgKyAxKToKICAgICAgICBlbWl0KCclNWQgICVzJyAlIChpLCBsaW5lc1tpIC0g"
    "MV1bOjIwMF0pKQogICAgaWYgYiA8IGxlbihsaW5lcykgYW5kIGIgPT0gYSArIDExOToKICAgICAg"
    "ICBlbWl0KCdbd2I6IDEyMC1saW5lIGxpbWl0OyBzaG93IHRoZSBuZXh0IHJhbmdlIGlmIG5lZWRl"
    "ZF0nKQoKClNDUkFUQ0ggPSByZS5jb21waWxlKHInXihyZXByb3xyZXByb2R1Y2V8c2NyYXRjaHxk"
    "ZWJ1Z3x0bXB8dGVtcHx0ZXN0X3JlcHJvfGNoZWNrfHZlcmlmeSlbXHctXSpcLihweXx0eHR8bG9n"
    "KSQnLCByZS5JKQpQUk9URUNURUQgPSByZS5jb21waWxlKHInKF58LykoY29uZnRlc3RcLnB5fHB5"
    "dGVzdFwuaW5pfHB5cHJvamVjdFwudG9tbHx0b3hcLmluaXxzZXR1cFwuY2ZnfFwucHl0ZXN0XC5p"
    "bmkpJCcpCgoKZGVmIGNtZF9kb25lKCk6CiAgICBwcm9ibGVtcywgbm90ZXMgPSBbXSwgW10KICAg"
    "IHNoKCdnaXQgYWRkIC1OIC4gMj4vZGV2L251bGwnKQogICAgYmFzZSA9ICdfc3dlZ2VtbWFfYmFz"
    "ZWxpbmUnCiAgICByYywgXywgXyA9IHNoKCdnaXQgcmV2LXBhcnNlIC1xIC0tdmVyaWZ5ICVzJyAl"
    "IGJhc2UpCiAgICBpZiByYyAhPSAwOgogICAgICAgIGJhc2UgPSAnSEVBRCcKICAgICMgcmVtb3Zl"
    "IG9idmlvdXMgc2NyYXRjaCBmaWxlcyB0aGUgYWdlbnQgY3JlYXRlZCBhdCB0aGUgcmVwbyByb290"
    "CiAgICByYywgYWRkZWRfZmlsZXMsIF8gPSBzaCgnZ2l0IGRpZmYgLS1uYW1lLW9ubHkgLS1kaWZm"
    "LWZpbHRlcj1BICVzJyAlIGJhc2UpCiAgICBmb3IgZiBpbiBhZGRlZF9maWxlcy5zcGxpdCgpOgog"
    "ICAgICAgIGlmICcvJyBub3QgaW4gZiBhbmQgU0NSQVRDSC5tYXRjaChmKToKICAgICAgICAgICAg"
    "dHJ5OgogICAgICAgICAgICAgICAgb3MucmVtb3ZlKG9zLnBhdGguam9pbihXUywgZikpCiAgICAg"
    "ICAgICAgICAgICBzaCgnZ2l0IHJtIC1xIC0tY2FjaGVkIC0tICVzIDI+L2Rldi9udWxsOyBnaXQg"
    "cmVzZXQgLXEgLS0gJXMgMj4vZGV2L251bGwnICUgKGYsIGYpKQogICAgICAgICAgICAgICAgbm90"
    "ZXMuYXBwZW5kKCdyZW1vdmVkIHNjcmF0Y2ggZmlsZSAlcyAoc2NyYXRjaCBmaWxlcyBiZWxvbmcg"
    "aW4gL3RtcCknICUgZikKICAgICAgICAgICAgZXhjZXB0IE9TRXJyb3I6CiAgICAgICAgICAgICAg"
    "ICBwYXNzCiAgICBzaCgnZ2l0IGFkZCAtTiAuIDI+L2Rldi9udWxsJykKICAgIHJjLCBuYW1lcywg"
    "XyA9IHNoKCdnaXQgZGlmZiAtLW5hbWUtb25seSAlcycgJSBiYXNlKQogICAgY2hhbmdlZCA9IFtu"
    "IGZvciBuIGluIG5hbWVzLnNwbGl0KCkgaWYgbl0KICAgIGlmIG5vdCBjaGFuZ2VkOgogICAgICAg"
    "IHByb2JsZW1zLmFwcGVuZCgnRU1QVFkgUEFUQ0g6IG5vIGZpbGUgZGlmZmVycyBmcm9tIHRoZSBv"
    "cmlnaW5hbC4gTWFrZSB5b3VyIGVkaXQgZmlyc3QuJykKICAgIGdyYWRlZCA9IFtjIGZvciBjIGlu"
    "IGNoYW5nZWQgaWYgbm90IGlzX3Rlc3RfcGF0aChjKSBhbmQgbm90IFBST1RFQ1RFRC5zZWFyY2go"
    "YyldCiAgICBpZ25vcmVkID0gW2MgZm9yIGMgaW4gY2hhbmdlZCBpZiBjIG5vdCBpbiBncmFkZWRd"
    "CiAgICBpZiBjaGFuZ2VkIGFuZCBub3QgZ3JhZGVkOgogICAgICAgIHByb2JsZW1zLmFwcGVuZCgn"
    "T25seSB0ZXN0L2NvbmZpZyBmaWxlcyBjaGFuZ2VkOyB0aG9zZSBhcmUgTk9UIGdyYWRlZC4gRWRp"
    "dCB0aGUgc291cmNlIGltcGxlbWVudGF0aW9uLicpCiAgICBpZiBpZ25vcmVkOgogICAgICAgIG5v"
    "dGVzLmFwcGVuZCgnbm90IGdyYWRlZCAoc3RyaXBwZWQpOiAlcycgJSAnLCAnLmpvaW4oaWdub3Jl"
    "ZCkpCiAgICByYywgc3RhdCwgXyA9IHNoKCdnaXQgZGlmZiAtLXN0YXQgJXMnICUgYmFzZSkKICAg"
    "IGVtaXQoJ3diIGRvbmU6IGRpZmYgdnMgJXMnICUgYmFzZSkKICAgIGZvciBsaW5lIGluIHN0YXQu"
    "c3BsaXRsaW5lcygpWy0xMjpdOgogICAgICAgIGVtaXQoJyAgJyArIGxpbmUpCiAgICByYywgZGlm"
    "ZiwgXyA9IHNoKCdnaXQgZGlmZiAtVTAgJXMgLS0gJXMnICUgKGJhc2UsICcgJy5qb2luKGdyYWRl"
    "ZCkpIGlmIGdyYWRlZCBlbHNlICd0cnVlJykKICAgIGFkZGVkID0gW2xbMTpdIGZvciBsIGluIGRp"
    "ZmYuc3BsaXRsaW5lcygpIGlmIGwuc3RhcnRzd2l0aCgnKycpIGFuZCBub3QgbC5zdGFydHN3aXRo"
    "KCcrKysnKV0KICAgIGRiZyA9IFtsLnN0cmlwKCkgZm9yIGwgaW4gYWRkZWQgaWYgcmUuc2VhcmNo"
    "KHInXGJwcmludFwofGJyZWFrcG9pbnRcKHxwZGJcLnNldF90cmFjZXxERUJVRycsIGwpXQogICAg"
    "aWYgZGJnOgogICAgICAgIHByb2JsZW1zLmFwcGVuZCgncG9zc2libGUgZGVidWcgbGluZXMgYWRk"
    "ZWQgKHJlbW92ZSB1bmxlc3MgdGhlIGlzc3VlIGFza3MgZm9yIG91dHB1dCk6ICcgKyAnIHwgJy5q"
    "b2luKGRbOjgwXSBmb3IgZCBpbiBkYmdbOjRdKSkKICAgICMgc2FtZSBjb2RlIHN0aWxsIGVsc2V3"
    "aGVyZT8gKHBhcnRpYWwgZml4ZXM6IGNoYW5nZWQgb25lIG9jY3VycmVuY2UsIG1pc3NlZCBpdHMg"
    "dHdpbikKICAgIHJlbW92ZWQgPSBbXQogICAgZm9yIGwgaW4gZGlmZi5zcGxpdGxpbmVzKCk6CiAg"
    "ICAgICAgaWYgbC5zdGFydHN3aXRoKCctJykgYW5kIG5vdCBsLnN0YXJ0c3dpdGgoJy0tLScpOgog"
    "ICAgICAgICAgICB0ID0gbFsxOl0uc3RyaXAoKQogICAgICAgICAgICBpZiBsZW4odCkgPj0gMjAg"
    "YW5kIG5vdCB0LnN0YXJ0c3dpdGgoKCcjJywgJyIiIicsICInJyciKSkgYW5kIHQgbm90IGluIHJl"
    "bW92ZWQ6CiAgICAgICAgICAgICAgICByZW1vdmVkLmFwcGVuZCh0KQogICAgdHdpbnMgPSBbXQog"
    "ICAgaWYgcmVtb3ZlZDoKICAgICAgICBmb3IgcmVsIGluIHB5X2ZpbGVzKCk6CiAgICAgICAgICAg"
    "IGlmIGlzX3Rlc3RfcGF0aChyZWwpOgogICAgICAgICAgICAgICAgY29udGludWUKICAgICAgICAg"
    "ICAgdHJ5OgogICAgICAgICAgICAgICAgbGluZXMgPSBvcGVuKG9zLnBhdGguam9pbihXUywgcmVs"
    "KSwgZXJyb3JzPSdyZXBsYWNlJykucmVhZCgpLnNwbGl0bGluZXMoKQogICAgICAgICAgICBleGNl"
    "cHQgT1NFcnJvcjoKICAgICAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgICAgIGZvciBpLCBs"
    "aW5lIGluIGVudW1lcmF0ZShsaW5lcywgMSk6CiAgICAgICAgICAgICAgICBpZiBsaW5lLnN0cmlw"
    "KCkgaW4gcmVtb3ZlZDoKICAgICAgICAgICAgICAgICAgICB0d2lucy5hcHBlbmQoJyVzOiVkICAl"
    "cycgJSAocmVsLCBpLCBsaW5lLnN0cmlwKClbOjkwXSkpCiAgICBpZiB0d2luczoKICAgICAgICBw"
    "cm9ibGVtcy5hcHBlbmQoJ2NvZGUgeW91IGNoYW5nZWQgc3RpbGwgZXhpc3RzIHVuY2hhbmdlZCBl"
    "bHNld2hlcmU7IGNoZWNrIHdoZXRoZXIgaXQgbmVlZHMgdGhlIHNhbWUgZml4OiAnICsgJyB8fCAn"
    "LmpvaW4odHdpbnNbOjRdKSkKICAgIGVudiA9IGRpY3Qob3MuZW52aXJvbikKICAgIGVudlsnUFlU"
    "SE9OUEFUSCddID0gb3MucGF0aHNlcC5qb2luKFtvcy5wYXRoLmpvaW4oV1MsICdzcmMnKSwgV1Ms"
    "IGVudi5nZXQoJ1BZVEhPTlBBVEgnLCAnJyldKQogICAgZW52WydQWVRIT05ET05UV1JJVEVCWVRF"
    "Q09ERSddID0gJzEnCiAgICBmb3IgZiBpbiBncmFkZWQ6CiAgICAgICAgaWYgbm90IGYuZW5kc3dp"
    "dGgoJy5weScpIG9yIG5vdCBvcy5wYXRoLmV4aXN0cyhvcy5wYXRoLmpvaW4oV1MsIGYpKToKICAg"
    "ICAgICAgICAgY29udGludWUKICAgICAgICB0cnk6CiAgICAgICAgICAgIGNvbXBpbGUob3Blbihv"
    "cy5wYXRoLmpvaW4oV1MsIGYpLCBlbmNvZGluZz0ndXRmLTgnLCBlcnJvcnM9J3JlcGxhY2UnKS5y"
    "ZWFkKCksIGYsICdleGVjJykKICAgICAgICBleGNlcHQgU3ludGF4RXJyb3IgYXMgZToKICAgICAg"
    "ICAgICAgcHJvYmxlbXMuYXBwZW5kKCdTWU5UQVggRVJST1IgaW4gJXMgbGluZSAlczogJXMnICUg"
    "KGYsIGUubGluZW5vLCBlLm1zZykpCiAgICAgICAgICAgIGNvbnRpbnVlCiAgICAgICAgbW9kID0g"
    "Zls6LTNdLnJlcGxhY2UoJy8nLCAnLicpCiAgICAgICAgaWYgbW9kLnN0YXJ0c3dpdGgoJ3NyYy4n"
    "KToKICAgICAgICAgICAgbW9kID0gbW9kWzQ6XQogICAgICAgIGlmIG1vZC5lbmRzd2l0aCgnLl9f"
    "aW5pdF9fJyk6CiAgICAgICAgICAgIG1vZCA9IG1vZFs6LTldCiAgICAgICAgaWYgbW9kLnN0YXJ0"
    "c3dpdGgoKCdkb2NzX3NyYy4nLCAnZG9jcy4nLCAnZXhhbXBsZXMuJywgJ3NjcmlwdHMuJykpOgog"
    "ICAgICAgICAgICBjb250aW51ZQogICAgICAgIHIgPSBzdWJwcm9jZXNzLnJ1bihbc3lzLmV4ZWN1"
    "dGFibGUsICctQicsICctYycsICdpbXBvcnQgaW1wb3J0bGliLHN5czsgaW1wb3J0bGliLmltcG9y"
    "dF9tb2R1bGUoc3lzLmFyZ3ZbMV0pJywgbW9kXSwKICAgICAgICAgICAgICAgICAgICAgICAgICAg"
    "Y3dkPVdTLCBjYXB0dXJlX291dHB1dD1UcnVlLCB0ZXh0PVRydWUsIGVudj1lbnYsIHRpbWVvdXQ9"
    "NDApCiAgICAgICAgaWYgci5yZXR1cm5jb2RlICE9IDA6CiAgICAgICAgICAgIGxhc3QgPSAoci5z"
    "dGRlcnIuc3RyaXAoKS5zcGxpdGxpbmVzKCkgb3IgWycnXSlbLTFdCiAgICAgICAgICAgIHByb2Js"
    "ZW1zLmFwcGVuZCgnSU1QT1JUIEZBSUxTIGZvciAlczogJXMnICUgKG1vZCwgbGFzdFs6MTYwXSkp"
    "CiAgICBmb3IgbiBpbiBub3RlczoKICAgICAgICBlbWl0KCdub3RlOiAnICsgbikKICAgIGlmIHBy"
    "b2JsZW1zOgogICAgICAgIGVtaXQoJ0ZJWCBGSVJTVDonKQogICAgICAgIGZvciBwIGluIHByb2Js"
    "ZW1zOgogICAgICAgICAgICBlbWl0KCcgIC0gJyArIHApCiAgICBlbHNlOgogICAgICAgIGVtaXQo"
    "J1JFQURZOiBwYXRjaCBpcyBub24tZW1wdHksIGNvbXBpbGVzIGFuZCBpbXBvcnRzLiBSZS1yZWFk"
    "IHRoZSBpc3N1ZSBvbmNlLCB0aGVuIGNhbGwgc3VibWl0X3BhdGNoLicpCgoKZGVmIGluc3RhbGxf"
    "Y29weSgpOgogICAgIyBjb3B5IHRoaXMgc2NyaXB0IGludG8gdGhlIHJlcG8ncyAuZ2l0IGRpciAo"
    "bmV2ZXIgcGFydCBvZiB0aGUgZGlmZikgc28gbGF0ZXIgY2FsbHMKICAgICMgY2FuIHJ1biB0aHJv"
    "dWdoIHJ1bl9jb21tYW5kOiBweXRob24zIC5naXQvd2IucHkgLS1maW5kICIuLi4iCiAgICB0cnk6"
    "CiAgICAgICAgc3JjID0gb3MucGF0aC5hYnNwYXRoKF9fZmlsZV9fKQogICAgZXhjZXB0IE5hbWVF"
    "cnJvcjoKICAgICAgICByZXR1cm4KICAgIGdkID0gb3MucGF0aC5qb2luKFdTLCAnLmdpdCcpCiAg"
    "ICBpZiBub3Qgb3MucGF0aC5pc2RpcihnZCkgb3Igb3MucGF0aC5hYnNwYXRoKHNyYykgPT0gb3Mu"
    "cGF0aC5qb2luKGdkLCAnd2IucHknKToKICAgICAgICByZXR1cm4KICAgIHRyeToKICAgICAgICBj"
    "b2RlID0gb3BlbihzcmMpLnJlYWQoKQogICAgICAgIGZvciBkc3QgaW4gKG9zLnBhdGguam9pbihn"
    "ZCwgJ3diLnB5JyksICcvdG1wL3diLnB5Jyk6CiAgICAgICAgICAgIHRyeToKICAgICAgICAgICAg"
    "ICAgIHdpdGggb3Blbihkc3QsICd3JykgYXMgZjoKICAgICAgICAgICAgICAgICAgICBmLndyaXRl"
    "KGNvZGUpCiAgICAgICAgICAgIGV4Y2VwdCBPU0Vycm9yOgogICAgICAgICAgICAgICAgcGFzcwog"
    "ICAgICAgIGVtaXQoJ1t3YiBpbnN0YWxsZWQ6IGZyb20gbm93IG9uIHVzZSBydW5fY29tbWFuZDog"
    "cHl0aG9uMyAuZ2l0L3diLnB5IC0tZmluZCAiYXxiIiAgLyAgLS1zaG93ICJmaWxlLnB5OjEtODAi"
    "ICAvICAtLWRvbmUgMV0nKQogICAgZXhjZXB0IE9TRXJyb3I6CiAgICAgICAgcGFzcwoKCmRlZiBt"
    "YWluKCk6CiAgICBpbnN0YWxsX2NvcHkoKQogICAgYXAgPSBhcmdwYXJzZS5Bcmd1bWVudFBhcnNl"
    "cigpCiAgICBhcC5hZGRfYXJndW1lbnQoJy0tZmluZCcpOyBhcC5hZGRfYXJndW1lbnQoJy0tc2hv"
    "dycpOyBhcC5hZGRfYXJndW1lbnQoJy0tZG9uZScpCiAgICBhLCBfID0gYXAucGFyc2Vfa25vd25f"
    "YXJncygpCiAgICB0cnk6CiAgICAgICAgaWYgYS5maW5kIGlzIG5vdCBOb25lOgogICAgICAgICAg"
    "ICBjbWRfZmluZChhLmZpbmQpCiAgICAgICAgZWxpZiBhLnNob3cgaXMgbm90IE5vbmU6CiAgICAg"
    "ICAgICAgIGNtZF9zaG93KGEuc2hvdykKICAgICAgICBlbGlmIGEuZG9uZSBpcyBub3QgTm9uZToK"
    "ICAgICAgICAgICAgY21kX2RvbmUoKQogICAgICAgIGVsc2U6CiAgICAgICAgICAgIGVtaXQoJ3di"
    "OiBwYXNzIGV4YWN0bHkgb25lIG9mIGZpbmQgLyBzaG93IC8gZG9uZScpCiAgICBleGNlcHQgRXhj"
    "ZXB0aW9uIGFzIGU6ICAjIG5ldmVyIGNyYXNoIHRoZSBhZ2VudCdzIHR1cm4KICAgICAgICBlbWl0"
    "KCd3YiBlcnJvcjogJXM6ICVzJyAlICh0eXBlKGUpLl9fbmFtZV9fLCBlKSkKICAgIGZsdXNoKCkK"
    "CgptYWluKCkK"
).decode()
os.makedirs(os.path.join(DST, "skills", "wb", "scripts"), exist_ok=True)
with open(os.path.join(DST, "skills", "wb", "SKILL.md"), "w") as f:
    f.write(SKILL_MD)
with open(os.path.join(DST, "skills", "wb", "scripts", "w.py"), "w") as f:
    f.write(W_PY)

for rel, text in [("agent.yaml", AGENT_YAML),
                  ("eval_config.yaml", EVAL_CONFIG),
                  ("configs/sampling.yaml", SAMPLING),
                  ("prompts/system.md", SYSTEM_MD)]:
    with open(os.path.join(DST, rel), "w") as f:
        f.write(text)

if os.path.exists(ZIP):
    os.remove(ZIP)
with zipfile.ZipFile(ZIP, "w", zipfile.ZIP_DEFLATED) as z:
    for dirpath, _, filenames in os.walk(DST):
        for name in filenames:
            full = os.path.join(dirpath, name)
            z.write(full, os.path.relpath(full, DST))

# Verify FROM THE ZIP
with zipfile.ZipFile(ZIP) as z:
    names = sorted(z.namelist())
    print("Files in zip:", names)
    assert "agent.yaml" in names
    assert not any(n.startswith(("sub_agents/", "adapters/")) for n in names)
    agent = z.read("agent.yaml").decode()
    for t in ["run_command", "edit_file", "get_status", "submit_patch"]:
        assert f"  - {t}\n" in agent, f"tool missing: {t}"
    for t in ["read_file", "write_file", "agent_tool", "adapter:"]:
        assert t not in agent, f"should be gone: {t}"
    s = z.read("configs/sampling.yaml").decode(); e = z.read("eval_config.yaml").decode()
    assert "temperature: 0\n" in s and "thinking_budget: 2048" in s and "max_output_tokens: 8192" in s
    assert "timeout_seconds: 20" in e and "max_tool_calls: 40" in e and "max_time_minutes: 8" in e
    p = z.read("prompts/system.md").decode()
    assert "When the issue is short" in p and "/tmp/probe.py" in p
    assert "{problem_description}" not in p and "do NOT use edit_file (the docstring" not in p
    for must in ["## Budget Checks", "Repository layout: run `ls`", "code 1 just means NO MATCH",
                 "s.replace(old, new, 1)", "py_compile", "PYTEST_EXIT", "Edit early:", "timeout 30 python3"]:
        assert must in p, f"prompt rule missing: {must}"
    print(agent); print(e); print(s)
    assert "NO `src/`" not in p
    assert "skills/wb/SKILL.md" in names and "skills/wb/scripts/w.py" in names, "skill files missing!"
    assert "skills:\n  - skills/wb" in agent, "skills not declared in agent.yaml!"
    assert z.read("skills/wb/SKILL.md").decode().startswith("---\nname: wb\n"), "SKILL.md frontmatter name must be wb"
    assert "Workbench skill" in p and "killed after 20 seconds" in p and "PYTHONPATH=src:. timeout 10 python3" in p and "python3 .git/wb.py --done 1" in p
    assert "install_copy()" in z.read("skills/wb/scripts/w.py").decode() and "os.getcwd()" in z.read("skills/wb/scripts/w.py").decode()
    compile(z.read("skills/wb/scripts/w.py").decode(), "w.py", "exec")
    print("v24 checks: terse-issue section, NO pinned issue, NO docstring rule, wb via run_command, 4 tools, thinking 2048, timeout 20, 40 calls / 8 min, budget checks, hygiene rules: OK")




# Smoke test: RUN_IDS = ["fastapi_14786","rich_2725","rich_3480","rich_3718","rich_4006","rich_4075"], tag = "v22_smoke"

