"""Stage 1 — Account monitoring (Haiku, cached prefix).

Runs only on pre-filtered accounts. For each, pulls the relevant CRM history and
asks the model for a risk/opportunity assessment.
"""
from __future__ import annotations

from stages.common import (account_summary, history_summary, load_prompt,
                           parse_results, system_prefix, usage_summary)

STAGE = "stage1_monitor"
TIER = "haiku"


def run(llm, crm, flagged, accounts_by_id, usage_by_acct) -> list[dict]:
    task = load_prompt("stage1_monitor.md")

    # Build one batched prompt over all flagged accounts (history retrieval is local).
    blocks = []
    for item in flagged:
        aid = item["account_id"]
        acc = accounts_by_id[aid]
        hist = crm.search_history(aid, "risk churn renewal adoption blocker")
        blocks.append(
            f"--- ACCOUNT {aid} ---\n"
            f"{account_summary(acc)}\n"
            f"Pre-filter reasons: {', '.join(item['reasons'])}.\n"
            f"{usage_summary(usage_by_acct.get(aid, []))}\n"
            f"{history_summary(hist)}"
        )
    user = f"{task}\n\nACCOUNTS IN THIS BATCH ({len(flagged)}):\n\n" + "\n\n".join(blocks)
    res = llm.complete(STAGE, TIER, system_prefix(), user, max_tokens=4000)

    by_id = {r.get("account_id"): r for r in parse_results(res.json())}
    results = []
    for item in flagged:
        parsed = by_id.get(item["account_id"], {"account_id": item["account_id"],
                                                 "risk_level": "medium", "risk_factors": [],
                                                 "opportunities": [], "recommended_action": "",
                                                 "confidence": 0.5})
        parsed["_prefilter_reasons"] = item["reasons"]
        results.append(parsed)
    return results
