"""Stage 2 — Prioritization (Sonnet).

Consumes Stage 1 risk assessments for the whole flagged portfolio and produces a
ranked attention list plus cross-account portfolio patterns.
"""
from __future__ import annotations

import json

from stages.common import load_prompt, system_prefix

STAGE = "stage2_prioritize"
TIER = "sonnet"


def run(llm, monitor_results, accounts_by_id) -> dict:
    task = load_prompt("stage2_prioritize.md")
    rows = []
    for r in monitor_results:
        acc = accounts_by_id.get(r.get("account_id"), {})
        rows.append({
            "account_id": r.get("account_id"),
            "risk_level": r.get("risk_level"),
            "risk_factors": r.get("risk_factors"),
            "opportunities": r.get("opportunities"),
            "renewal_date": acc.get("renewal_date"),
            "contract_value": acc.get("contract_value"),
        })
    user = f"{task}\n\nToday's flagged accounts (from monitoring):\n{json.dumps(rows, indent=2)}"
    res = llm.complete(STAGE, TIER, system_prefix(), user, max_tokens=2500)
    return res.json()
