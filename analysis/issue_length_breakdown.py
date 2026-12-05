"""Solve rate by how much the issue text actually says.

Finding: about a third of the dev tasks are one-line PR titles ("X fix, Fixes <link>")
whose real bug report lives on a linked GitHub page the agent cannot open. Those tasks
are solved far less often than tasks with a detailed issue.

Usage:
    python3 analysis/issue_length_breakdown.py tasks.jsonl results/dev_v17_84tasks.csv

tasks.jsonl comes from the competition dataset (not included in this repo).
The CSV is a dev-run result with columns id,resolved,...
"""
import csv
import json
import re
import sys


def info_chars(problem_statement):
    """Length of the issue text once links and extra whitespace are removed."""
    text = re.sub(r"https?://\S+", "", problem_statement)
    return len(re.sub(r"\s+", " ", text).strip())


def main(tasks_path, results_path):
    tasks = {}
    with open(tasks_path) as f:
        for line in f:
            t = json.loads(line)
            tasks[t["instance_id"]] = t
    with open(results_path) as f:
        rows = [r for r in csv.DictReader(f) if r["id"] in tasks]

    buckets = [(0, 150), (150, 400), (400, 1000), (1000, 10**9)]
    print(f"{'issue text (chars)':<20}{'tasks':>6}{'solved':>8}{'rate':>7}")
    for lo, hi in buckets:
        group = [r for r in rows if lo <= info_chars(tasks[r["id"]]["problem_statement"]) < hi]
        if not group:
            continue
        solved = sum(r["resolved"] == "True" for r in group)
        label = f"{lo}-{hi if hi < 10**9 else '...'}"
        print(f"{label:<20}{len(group):>6}{solved:>8}{solved / len(group):>7.0%}")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])
