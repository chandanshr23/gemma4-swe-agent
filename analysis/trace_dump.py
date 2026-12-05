"""Print one task's issue, the gold change, and the agent's condensed tool trajectory.

Usage:
    python3 analysis/trace_dump.py tasks.jsonl path/to/results/traces rich_3521 [more ids...]

tasks.jsonl comes from the competition dataset (not included in this repo).
Traces are the per-task JSON files written by the swegemma eval harness.
"""
import json
import os
import re
import sys


def short(x, n):
    return re.sub(r"\s+", " ", str(x))[:n]


def main(tasks_path, traces_dir, ids):
    tasks = {}
    with open(tasks_path) as f:
        for line in f:
            t = json.loads(line)
            tasks[t["instance_id"]] = t

    for tid in ids:
        t = tasks[tid]
        with open(os.path.join(traces_dir, f"trace_{tid}.json")) as f:
            trace = json.load(f)
        gold_files = re.findall(r"^\+\+\+ b/(\S+)", t["patch"], re.M)
        gold_lines = [l for l in t["patch"].splitlines()
                      if l.startswith(("+", "-")) and not l.startswith(("+++", "---"))]
        print("#" * 8, tid, "| gold files:", gold_files)
        print("ISSUE:", short(t["problem_statement"], 350))
        print("GOLD CHANGE:", short(" / ".join(gold_lines[:8]), 400))

        n = 0
        for step in trace["steps"]:
            for call in step.get("tool_calls") or []:
                n += 1
                args = call.get("arguments", {})
                shown = args.get("command") or json.dumps(args)
                print(f"  {n:>2} {call['function_name']:<16} {short(shown, 150)}")
        print()


if __name__ == "__main__":
    if len(sys.argv) < 4:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2], sys.argv[3:])
