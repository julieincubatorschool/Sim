"""
build_dashboard.py — consolidate run outputs into a self-contained dashboard.

Reads outputs/<run_id>/*.json + logs/token_usage.csv, aggregates per-stage token
counts and cost, projects annual cost at 750-account production volumes using the
MEASURED per-call costs, and writes:
  * outputs/simulation_data.json  (the consolidated data)
  * dashboard.html                (single file, data baked in, no server/CDN/key)

Usage:  python build_dashboard.py --run-id run_01
"""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = BASE_DIR / "outputs"
LOG_PATH = BASE_DIR / "logs" / "token_usage.csv"

# Annual production call volumes at 750-account scale (mirror the Token Math Sheet).
FAN_IN = 0.49
PROD_ANNUAL_CALLS = {
    "stage1_monitor": round(750 * FAN_IN * 260),   # pre-filtered daily scan
    "stage2_prioritize": 260,                       # 1 / business day
    "stage3_inbound": 30 * 52,                       # 30 tickets / week
    "stage4_concierge": 12 * 52,                     # 12 check-ins / week
    "stage5_quality": 20 * 52,                       # ~20 outputs / week
    "stage6_intervention": 26,                       # biweekly
}
STAGE_LABELS = {
    "stage1_monitor": "1 · Account Monitoring",
    "stage2_prioritize": "2 · Prioritization",
    "stage3_inbound": "3 · Inbound Issues",
    "stage4_concierge": "4 · Meeting Concierge",
    "stage5_quality": "5 · Quality Review",
    "stage6_intervention": "6 · Intervention Design",
}


def _load(run_dir: Path, name: str):
    p = run_dir / name
    return json.loads(p.read_text(encoding="utf-8")) if p.exists() else None


def aggregate_tokens(run_id: str) -> dict:
    """Per-stage token + cost aggregation for one run, from the usage log."""
    agg: dict[str, dict] = {}
    all_runs: dict[str, dict] = {}
    if LOG_PATH.exists():
        with LOG_PATH.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                stage = row["stage"]
                bucket = agg if row["run_id"] == run_id else None
                for store, key in ((agg, row["run_id"] == run_id), (all_runs, True)):
                    if not key:
                        continue
                    s = store.setdefault(stage, {"calls": 0, "input": 0, "cache_read": 0,
                                                 "output": 0, "cost": 0.0})
                    s["calls"] += 1
                    s["input"] += int(row["input_tokens"])
                    s["cache_read"] += int(row["cache_read_tokens"])
                    s["output"] += int(row["output_tokens"])
                    s["cost"] += float(row["cost_usd"])
    return {"this_run": agg, "all_runs": all_runs}


def build(run_id: str) -> dict:
    run_dir = OUTPUTS_DIR / run_id
    tok = aggregate_tokens(run_id)
    this_run = tok["this_run"]

    run_cost = sum(s["cost"] for s in this_run.values())
    run_input = sum(s["input"] for s in this_run.values())
    run_cache = sum(s["cache_read"] for s in this_run.values())
    run_output = sum(s["output"] for s in this_run.values())
    cache_savings = (run_cache / (run_input + run_cache)) if (run_input + run_cache) else 0.0

    # Projected annual at 750-account scale using measured PER-ITEM cost per stage.
    # Stages are batched, so divide the stage's run cost by the number of items it
    # processed (not the number of API calls) before applying per-item annual volumes.
    # stage2/stage6 are one logical op per run, so their divisor is the call count.
    item_divisor = {
        "stage1_monitor": len(_load(run_dir, "stage1_monitor.json") or []),
        "stage3_inbound": len(_load(run_dir, "stage3_inbound.json") or []),
        "stage4_concierge": len(_load(run_dir, "stage4_concierge.json") or []),
        "stage5_quality": len(_load(run_dir, "stage5_quality.json") or []),
    }
    projected_annual = 0.0
    stage_projection = {}
    for stage, annual_calls in PROD_ANNUAL_CALLS.items():
        s = this_run.get(stage)
        divisor = item_divisor.get(stage) or (s["calls"] if s else 1) or 1
        per_item = (s["cost"] / divisor) if s else 0.0
        stage_cost = per_item * annual_calls
        projected_annual += stage_cost
        stage_projection[stage] = {
            "annual_calls": annual_calls, "per_call": per_item, "annual_cost": stage_cost,
        }

    # avg cost per end-to-end run across all runs
    runs = {}
    if LOG_PATH.exists():
        with LOG_PATH.open(encoding="utf-8") as f:
            for row in csv.DictReader(f):
                runs.setdefault(row["run_id"], 0.0)
                runs[row["run_id"]] += float(row["cost_usd"])
    live_runs = {k: v for k, v in runs.items() if not k.endswith("test")}
    avg_run_cost = sum(live_runs.values()) / len(live_runs) if live_runs else run_cost

    prefilter = _load(run_dir, "prefilter.json") or {"flagged": [], "skipped": []}

    return {
        "run_id": run_id,
        "kpis": {
            "portfolio_demo": 18, "portfolio_design": 750,
            "flagged": len(prefilter["flagged"]), "skipped": len(prefilter["skipped"]),
            "run_cost": run_cost, "avg_run_cost": avg_run_cost,
            "input_tokens": run_input, "cache_read_tokens": run_cache,
            "output_tokens": run_output, "cache_savings": cache_savings,
            "projected_annual": projected_annual, "budget": 50000,
            "utilization": projected_annual / 50000,
            "runs_measured": len(live_runs),
        },
        "stage_tokens": this_run,
        "stage_projection": stage_projection,
        "stage_labels": STAGE_LABELS,
        "prefilter": prefilter,
        "stages": {
            "stage1_monitor": _load(run_dir, "stage1_monitor.json"),
            "stage2_prioritize": _load(run_dir, "stage2_prioritize.json"),
            "stage3_inbound": _load(run_dir, "stage3_inbound.json"),
            "stage4_concierge": _load(run_dir, "stage4_concierge.json"),
            "stage5_quality": _load(run_dir, "stage5_quality.json"),
            "stage6_intervention": _load(run_dir, "stage6_intervention.json"),
        },
        "approvals": _load(run_dir, "approvals.json") or [],
        "crm_log": _load(run_dir, "crm_access_log.json") or [],
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="run_01")
    args = ap.parse_args()

    sim = build(args.run_id)
    (OUTPUTS_DIR / "simulation_data.json").write_text(
        json.dumps(sim, indent=2), encoding="utf-8")

    html = HTML_TEMPLATE.replace("/*DATA*/", json.dumps(sim))
    (BASE_DIR / "dashboard.html").write_text(html, encoding="utf-8")
    k = sim["kpis"]
    print(f"[dashboard] run {args.run_id}: run_cost ${k['run_cost']:.4f}, "
          f"projected annual ${k['projected_annual']:,.0f} "
          f"({k['utilization']:.0%} of budget) -> dashboard.html")


# The HTML template lives in dashboard_template.py to keep this file readable.
from dashboard_template import HTML_TEMPLATE  # noqa: E402

if __name__ == "__main__":
    main()
