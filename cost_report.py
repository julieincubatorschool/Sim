"""
cost_report.py — aggregate measured token usage across all runs into cost_report.md.

Reads logs/token_usage.csv and reports, per workflow stage:
  * number of calls, avg input / cache-read / output tokens, avg cost per call
  * measured average cost per end-to-end run
  * cache-read savings
These per-stage measured averages are the source numbers for the Token Math Sheet
(Submission A). Excludes runs whose id ends in 'test'.

Usage:  python cost_report.py
"""
from __future__ import annotations

import csv
import json
from collections import defaultdict
from pathlib import Path

from llm import SHEET_PRICING

BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "logs" / "token_usage.csv"
OUT_PATH = BASE_DIR / "cost_report.md"
JSON_PATH = BASE_DIR / "cost_report.json"

STAGE_ORDER = ["stage1_monitor", "stage2_prioritize", "stage3_inbound",
               "stage4_concierge", "stage5_quality", "stage6_intervention"]


def main() -> None:
    if not LOG_PATH.exists():
        print("No token_usage.csv yet — run the pipeline first.")
        return

    per_stage = defaultdict(lambda: {"calls": 0, "in": 0, "cr": 0, "out": 0, "cost": 0.0, "tier": ""})
    per_run = defaultdict(float)
    runs = set()
    with LOG_PATH.open(encoding="utf-8") as f:
        for row in csv.DictReader(f):
            if row["run_id"].endswith("test"):
                continue
            runs.add(row["run_id"])
            per_run[row["run_id"]] += float(row["cost_usd"])
            s = per_stage[row["stage"]]
            s["calls"] += 1
            s["in"] += int(row["input_tokens"])
            s["cr"] += int(row["cache_read_tokens"])
            s["out"] += int(row["output_tokens"])
            s["cost"] += float(row["cost_usd"])
            s["tier"] = row["tier"]

    if not runs:
        print("No non-test runs found. Run: python run_pipeline.py --run-id run_01")
        return

    n_runs = len(runs)
    avg_run_cost = sum(per_run.values()) / n_runs
    total_cr = sum(s["cr"] for s in per_stage.values())
    total_in = sum(s["in"] for s in per_stage.values())
    cache_savings = total_cr / (total_in + total_cr) if (total_in + total_cr) else 0

    lines = [
        "# Cost Report — measured from real API runs",
        "",
        f"Runs measured: **{n_runs}** ({', '.join(sorted(runs))})",
        f"Measured average cost per end-to-end run: **${avg_run_cost:.4f}**",
        f"Cache-read share of input tokens: **{cache_savings:.0%}**",
        "",
        "Priced with the assessment Token Math 'Pricing Reference' values so these",
        "numbers map directly onto Submission A.",
        "",
        "## Per-stage averages (per call)",
        "",
        "| Stage | Tier | Calls | Avg in | Avg cache-read | Avg out | Avg $/call |",
        "|---|---|--:|--:|--:|--:|--:|",
    ]
    for stage in STAGE_ORDER:
        s = per_stage.get(stage)
        if not s or not s["calls"]:
            continue
        c = s["calls"]
        lines.append(
            f"| {stage} | {s['tier']} | {c} | {s['in']//c:,} | {s['cr']//c:,} | "
            f"{s['out']//c:,} | ${s['cost']/c:.5f} |"
        )
    # per-run totals
    lines += ["", "## Per-run total cost", "", "| Run | Cost |", "|---|--:|"]
    for r in sorted(per_run):
        lines.append(f"| {r} | ${per_run[r]:.4f} |")

    OUT_PATH.write_text("\n".join(lines), encoding="utf-8")

    # Machine-readable per-stage averages for the Token Math Sheet filler.
    stages_json = {}
    for stage, s in per_stage.items():
        c = s["calls"] or 1
        stages_json[stage] = {
            "tier": s["tier"], "calls": s["calls"],
            "avg_input": round(s["in"] / c), "avg_cache_read": round(s["cr"] / c),
            "avg_output": round(s["out"] / c), "avg_cost": s["cost"] / c,
        }
    JSON_PATH.write_text(json.dumps({
        "n_runs": n_runs, "avg_run_cost": avg_run_cost,
        "cache_savings": cache_savings, "stages": stages_json,
    }, indent=2), encoding="utf-8")
    print(f"[cost_report] {n_runs} runs, avg ${avg_run_cost:.4f}/run -> {OUT_PATH.name} + {JSON_PATH.name}")


if __name__ == "__main__":
    main()
