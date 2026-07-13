"""
demo.py — reproduce the full Submission B deliverable in one command.

Runs the pipeline 5x (representative end-to-end runs), then the scale projection,
the cost report, and builds the dashboard from the latest run.

Usage:
  python demo.py            # live Anthropic API (needs ANTHROPIC_API_KEY)
  python demo.py --offline  # deterministic mock, no key
"""
from __future__ import annotations

import subprocess
import sys

N_RUNS = 5
OFFLINE = "--offline" in sys.argv


def run(cmd: list[str]) -> None:
    print(f"\n$ {' '.join(cmd)}")
    r = subprocess.run([sys.executable, *cmd])
    if r.returncode != 0:
        print(f"!! command failed ({r.returncode}); continuing")


def main() -> None:
    for i in range(1, N_RUNS + 1):
        cmd = ["run_pipeline.py", "--run-id", f"run_{i:02d}"]
        if OFFLINE:
            cmd.append("--offline")
        run(cmd)
    run(["scale_projection.py"])
    run(["cost_report.py"])
    run(["resolve_approvals.py"])
    run(["build_dashboard.py", "--run-id", f"run_{N_RUNS:02d}"])
    print("\nDone. Open dashboard.html and see cost_report.md / outputs/.")


if __name__ == "__main__":
    main()
