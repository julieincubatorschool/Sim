"""Stage 3 — Inbound issue handling (Haiku triage; Sonnet for High severity).

Routes each support ticket to immediate / scheduled / escalate, drafts the action,
reuses prior CRM resolutions, gates customer-facing/high-severity items to the
human queue, and writes the resolution path back to the CRM.
"""
from __future__ import annotations

from datetime import date

from approvals import Approvals
from stages.common import (account_summary, history_summary, load_prompt,
                           parse_results, system_prefix)

STAGE = "stage3_inbound"


def _renewal_within_days(acc: dict, days: int, today: str) -> bool:
    try:
        y, m, d = map(int, acc["renewal_date"].split("-"))
        ty, tm, td = map(int, today.split("-"))
        return 0 <= (date(y, m, d) - date(ty, tm, td)).days <= days
    except Exception:
        return False


def _ticket_block(t, acc, hist, today) -> str:
    renewal_soon = _renewal_within_days(acc, 45, today)
    return (
        f"--- TICKET {t['ticket_id']} (account {t['account_id']}) ---\n"
        f"{account_summary(acc)}\n"
        f"Renewal within 45 days: {renewal_soon}.\n"
        f"[{t['severity']}] {t['issue_summary']} (sentiment {t['customer_sentiment']}). "
        f"Frontline: {t['frontline_notes']}. Status: {t['current_status']}.\n"
        f"{history_summary(hist)}"
    )


def _run_group(llm, crm, approvals, tickets, accounts_by_id, today, tier) -> list[dict]:
    if not tickets:
        return []
    task = load_prompt("stage3_inbound.md")
    blocks = []
    for t in tickets:
        acc = accounts_by_id.get(t["account_id"], {})
        hist = crm.search_history(t["account_id"], t["issue_summary"])
        blocks.append(_ticket_block(t, acc, hist, today))
    user = f"{task}\n\nTICKETS IN THIS BATCH ({len(tickets)}):\n\n" + "\n\n".join(blocks)
    res = llm.complete(STAGE, tier, system_prefix(), user, max_tokens=4000)
    by_id = {r.get("ticket_id"): r for r in parse_results(res.json())}

    out = []
    for t in tickets:
        parsed = by_id.get(t["ticket_id"], {
            "ticket_id": t["ticket_id"], "account_id": t["account_id"],
            "route": "scheduled", "severity": t["severity"],
            "drafted_action": "", "rationale": "", "confidence": 0.5,
        })
        gate, reason = Approvals.should_gate(
            "escalation" if parsed.get("route") == "escalate" else "ticket",
            severity=parsed.get("severity", t["severity"]),
            confidence=float(parsed.get("confidence", 1.0)),
            customer_facing=True,
        )
        parsed["needs_human_review"] = gate
        if gate:
            approvals.gate(STAGE, "ticket_action", t["ticket_id"], t["account_id"], parsed, reason)
        crm.write_resolution(
            t["account_id"], issue=t["issue_summary"],
            resolution=f"[{parsed.get('route')}] {parsed.get('drafted_action','')}",
            stage=STAGE,
        )
        parsed["_tier"] = tier
        out.append(parsed)
    return out


def run(llm, crm, approvals: Approvals, tickets, accounts_by_id, today) -> list[dict]:
    # Batch by tier: Haiku for non-High, Sonnet for High severity.
    high = [t for t in tickets if t["severity"].lower() == "high"]
    rest = [t for t in tickets if t["severity"].lower() != "high"]
    results = _run_group(llm, crm, approvals, rest, accounts_by_id, today, "haiku")
    results += _run_group(llm, crm, approvals, high, accounts_by_id, today, "sonnet")
    # preserve original ticket order
    order = {t["ticket_id"]: i for i, t in enumerate(tickets)}
    results.sort(key=lambda r: order.get(r.get("ticket_id"), 999))
    return results
