"""Stage 5 — Output quality review (Sonnet, cached rubric).

Scores each junior/customer-facing draft against its tagged quality standards,
decides overall pass, routes corrections, and gates failed outputs for human review.
"""
from __future__ import annotations

from approvals import Approvals
from stages.common import account_summary, load_prompt, parse_results, system_prefix

STAGE = "stage5_quality"
TIER = "sonnet"


def run(llm, approvals: Approvals, outputs, accounts_by_id, standards_by_id) -> list[dict]:
    task = load_prompt("stage5_quality.md")

    blocks = []
    for o in outputs:
        acc = accounts_by_id.get(o["account_id"], {})
        std_ids = [s for s in o["quality_standard_ids"].split(";") if s]
        std_text = "; ".join(
            f"{sid}: {standards_by_id[sid]['description']}"
            for sid in std_ids if sid in standards_by_id
        )
        blocks.append(
            f"--- OUTPUT {o['output_id']} (account {o['account_id']}) ---\n"
            f"{account_summary(acc)}\n"
            f"Type: {o['output_type']}. Intended action: {o['intended_customer_action']}.\n"
            f"DRAFT TEXT: \"{o['draft_text']}\"\n"
            f"Applicable standards: {std_text}"
        )
    user = f"{task}\n\nDRAFTS IN THIS BATCH ({len(outputs)}):\n\n" + "\n\n".join(blocks)
    res = llm.complete(STAGE, TIER, system_prefix(), user, max_tokens=4000)
    by_id = {r.get("output_id"): r for r in parse_results(res.json())}

    results = []
    for o in outputs:
        parsed = by_id.get(o["output_id"], {
            "output_id": o["output_id"], "account_id": o["account_id"],
            "standards": [], "overall_pass": True,
            "correction_routing": "none", "confidence": 0.5})
        if not parsed.get("overall_pass", True):
            parsed["needs_human_review"] = True
            approvals.gate(STAGE, "quality_correction", o["output_id"], o["account_id"],
                           parsed, f"Draft failed quality review -> route to "
                           f"{parsed.get('correction_routing','author')}.")
        results.append(parsed)
    return results
