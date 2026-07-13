"""Stage 6 — Targeted intervention planning (Opus).

Runs biweekly. Takes the declining segment surfaced by monitoring + prioritization
and designs a corrective playbook with a success metric and measurement plan.
Always gated for human sign-off, and the plan is persisted to CRM memory.
"""
from __future__ import annotations

import json

from approvals import Approvals
from stages.common import load_prompt, system_prefix

STAGE = "stage6_intervention"
TIER = "opus"


def run(llm, crm, approvals: Approvals, monitor_results, accounts_by_id) -> dict | None:
    # Declining segment: high/medium risk accounts with a declining usage trend.
    segment = []
    for r in monitor_results:
        aid = r.get("account_id")
        acc = accounts_by_id.get(aid, {})
        if acc.get("product_usage_trend") == "declining" and r.get("risk_level") in ("high", "medium"):
            segment.append({
                "account_id": aid,
                "risk_level": r.get("risk_level"),
                "risk_factors": r.get("risk_factors"),
                "renewal_date": acc.get("renewal_date"),
                "notes": acc.get("notes"),
            })
    if not segment:
        return None

    task = load_prompt("stage6_intervention.md")
    user = (f"{task}\n\nDeclining segment (from monitoring + prioritization):\n"
            f"{json.dumps(segment, indent=2)}")
    res = llm.complete(STAGE, TIER, system_prefix(), user, max_tokens=1100)
    parsed = res.json()
    parsed["needs_human_review"] = True
    approvals.gate(STAGE, "intervention_plan", parsed.get("segment", "segment"),
                   "PORTFOLIO", parsed, "Intervention requires sign-off before deploy.")
    for a in parsed.get("accounts", []):
        crm.write_resolution(a, issue="declining-segment intervention",
                             resolution=parsed.get("success_metric", ""), stage=STAGE)
    return parsed
