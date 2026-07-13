"""
run_pipeline.py — single entry point that runs the full customer-success
workflow end-to-end on the provided synthetic dataset.

Stages:
  1 Account monitoring   (Haiku, pre-filtered, cached prefix)
  2 Prioritization       (Sonnet)
  3 Inbound issues       (Haiku triage; Sonnet for High severity)
  4 Meeting concierge    (Sonnet, cached prefix)
  5 Quality review       (Sonnet)
  6 Intervention design  (Opus)

Cross-cutting: CRM memory (read + write-back), context caching, human-in-the-loop
approvals, and per-call token/cost logging to logs/token_usage.csv.

Usage:
  python run_pipeline.py --run-id run_01          # real Anthropic API calls
  python run_pipeline.py --run-id run_01 --offline # deterministic, no API key
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import load_env
load_env.load()  # populate ANTHROPIC_API_KEY from .env if present (existing env wins)

import data
from approvals import Approvals
from crm import CRM
from llm import LLM
from prefilter import filter_portfolio
from stages import (stage_1_monitor, stage_2_prioritize, stage_3_inbound,
                    stage_4_concierge, stage_5_quality, stage_6_intervention)

BASE_DIR = Path(__file__).resolve().parent
OUTPUTS_DIR = BASE_DIR / "outputs"


def _save(run_dir: Path, name: str, obj) -> None:
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / name).write_text(json.dumps(obj, indent=2), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-id", default="run_01")
    ap.add_argument("--offline", action="store_true",
                    help="Use the deterministic mock provider (no API key).")
    args = ap.parse_args()

    run_dir = OUTPUTS_DIR / args.run_id
    d = data.load_all()
    accounts_by_id = data.index_by(d["accounts"], "account_id")
    usage_by_acct = data.usage_by_account(d["usage_events"])
    standards_by_id = data.index_by(d["quality_standards"], "standard_id")
    open_tickets_by_acct: dict[str, list[dict]] = {}
    for t in d["support_tickets"]:
        open_tickets_by_acct.setdefault(t["account_id"], []).append(t)

    llm = LLM(run_id=args.run_id, offline=args.offline)
    crm = CRM()
    approvals = Approvals(run_id=args.run_id)

    mode = "OFFLINE (mock)" if args.offline else "LIVE (Anthropic API)"
    print(f"=== Customer Success workflow :: {args.run_id} :: {mode} ===")

    # Stage 1 — pre-filter then monitor
    flagged, skipped = filter_portfolio(d["accounts"], usage_by_acct)
    print(f"[prefilter] {len(flagged)}/{len(d['accounts'])} accounts flagged "
          f"({len(skipped)} skipped, zero-cost)")
    monitor = stage_1_monitor.run(llm, crm, flagged, accounts_by_id, usage_by_acct)
    print(f"[stage 1] monitored {len(monitor)} accounts")

    # Stage 2 — prioritize
    priorities = stage_2_prioritize.run(llm, monitor, accounts_by_id)
    print(f"[stage 2] ranked {len(priorities.get('ranked', []))} accounts, "
          f"{len(priorities.get('portfolio_patterns', []))} portfolio pattern(s)")

    # Stage 3 — inbound issues
    inbound = stage_3_inbound.run(llm, crm, approvals, d["support_tickets"],
                                  accounts_by_id, data.TODAY)
    routes = {}
    for r in inbound:
        routes[r.get("route", "?")] = routes.get(r.get("route", "?"), 0) + 1
    print(f"[stage 3] handled {len(inbound)} tickets -> {routes}")

    # Stage 4 — proactive meeting concierge
    concierge = stage_4_concierge.run(llm, crm, approvals, d["scheduled_checkins"],
                                      accounts_by_id, usage_by_acct, open_tickets_by_acct)
    print(f"[stage 4] prepared {len(concierge)} proactive meeting briefs")

    # Stage 5 — quality review
    quality = stage_5_quality.run(llm, approvals, d["junior_outputs"],
                                  accounts_by_id, standards_by_id)
    failed = sum(1 for q in quality if not q.get("overall_pass", True))
    print(f"[stage 5] reviewed {len(quality)} outputs -> {failed} failed quality")

    # Stage 6 — targeted intervention
    intervention = stage_6_intervention.run(llm, crm, approvals, monitor, accounts_by_id)
    seg = intervention.get("segment") if intervention else "none"
    print(f"[stage 6] intervention designed for segment: {seg}")

    # Human-in-the-loop queue + CRM persistence
    queue_path = approvals.flush()
    crm.persist()
    print(f"[HITL] {len(approvals.items)} items need human review -> {queue_path.name}")

    # Save all stage outputs for this run
    _save(run_dir, "stage1_monitor.json", monitor)
    _save(run_dir, "stage2_prioritize.json", priorities)
    _save(run_dir, "stage3_inbound.json", inbound)
    _save(run_dir, "stage4_concierge.json", concierge)
    _save(run_dir, "stage5_quality.json", quality)
    _save(run_dir, "stage6_intervention.json", intervention or {})
    _save(run_dir, "prefilter.json", {"flagged": flagged, "skipped": skipped})
    _save(run_dir, "approvals.json", approvals.items)
    _save(run_dir, "crm_access_log.json", crm.access_log)

    # Escalations report
    escalations = [r for r in inbound if r.get("route") == "escalate"]
    esc_md = ["# Escalations\n"]
    for e in escalations:
        esc_md.append(
            f"- **{e['ticket_id']}** ({e['account_id']}) severity {e.get('severity')} "
            f"-> owner/path in action: {e.get('drafted_action')}  \n"
            f"  _{e.get('rationale','')}_ (SLA: 24h ack, human-approved)"
        )
    (run_dir / "escalations.md").write_text("\n".join(esc_md), encoding="utf-8")

    print(f"[done] outputs written to {run_dir}")

    # Evaluation / reliability gate
    import evals
    results = evals.evaluate(args.run_id, strict=not args.offline)
    failed_required = [c for c in results if c["required"] and not c["passed"]]
    print(f"[evals] {len(results)} checks, {len(failed_required)} required failure(s)")
    for c in results:
        if not c["passed"]:
            tag = "FAIL" if c["required"] else "warn"
            print(f"        [{tag}] {c['name']} — {c['detail']}")
    return 1 if failed_required else 0


if __name__ == "__main__":
    raise SystemExit(main())
