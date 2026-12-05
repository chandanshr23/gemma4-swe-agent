"""Estimate whether a config fits the grader's 12-hour limit.

The grader runs the ~120 hidden tasks one at a time, and the 12 hours include sandbox
setup. This projects total runtime from a dev run's per-task durations.

Note: dev durations also include the dev grader's own test run (up to 300 s when a
test hangs), which the real grader does not count, so this errs on the high side.

Usage:
    python3 analysis/runtime_budget.py results/dev_v17_84tasks.csv [n_hidden_tasks]
"""
import csv
import statistics
import sys


def main(path, n_tasks):
    with open(path) as f:
        durations = sorted(float(r["duration_s"]) for r in csv.DictReader(f))
    mean = statistics.mean(durations)
    p95 = durations[int(0.95 * (len(durations) - 1))]
    print(f"tasks in run      : {len(durations)}")
    print(f"mean / p95 per task: {mean:.0f} s / {p95:.0f} s")
    print(f"projected for {n_tasks} tasks: {mean * n_tasks / 3600:.1f} h (limit 12 h)")


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) == 3 else 120)
