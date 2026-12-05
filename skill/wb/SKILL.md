---
name: wb
description: Workbench for this repository. find ranks the files and lines most related to the issue with short output that is never silently cut; show prints a numbered line range; done runs the final pre-submit checks on your patch.
---
All calls: run_skill_script with skill_name "wb", file_path "w.py", and ONE args key:

- `{"find": "name1|name2|error text"}`: ranks source files by how many of the terms they contain and prints the best matching lines. Use exact names, error text and quoted strings from the issue.
- `{"show": "path/to/file.py:120-200"}`: prints numbered lines (max 120 per call).
- `{"done": "1"}`: run right before submit_patch. Shows the diff summary, compiles and imports every changed file, removes obvious scratch files at the repo root, and flags debug prints, lines you changed that still exist unchanged elsewhere (a missed second occurrence), protected files (tests, conftest.py, pyproject.toml, setup.cfg are NOT graded) and an empty patch. If it prints FIX FIRST, fix those items and run done again.
