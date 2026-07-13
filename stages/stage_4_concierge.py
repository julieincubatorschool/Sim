"""Stage 4 — Proactive meeting concierge (Sonnet, cached prefix).

Trigger-driven by upcoming check-ins. For each scheduled check-in, proactively
assembles a prep brief pulling account health + usage + open tickets + prior-call
continuity from CRM memory, then gates the brief for human review before send.
"""
from __future__ import annotations

from approvals import Approvals
from stages.common import (account_summary, chunk, history_summary, load_prompt,
                           parse_results, system_prefix, usage_summary)

STAGE = "stage4_concierge"
TIER = "sonnet"
GROUP = 6  # briefs are long; batch in small groups to avoid truncation


def _checkin_block(ci, acc, hist, usage, open_tix) -> str:
    tix_line = ("Open tickets: " + "; ".join(
        f"[{t['severity']}] {t['issue_summary']}" for t in open_tix)) \
        if open_tix else "No open tickets."
    return (
        f"--- CHECK-IN {ci['checkin_id']} (account {ci['account_id']}) ---\n"
        f"On {ci['scheduled_date']} ({ci['checkin_type']}, priority {ci['priority']}). "
        f"Topics: {ci['topics_to_cover']}.\n"
        f"{account_summary(acc)}\n{usage}\n{tix_line}\n{hist}"
    )


def run(llm, crm, approvals: Approvals, checkins, accounts_by_id, usage_by_acct,
        open_tickets_by_acct) -> list[dict]:
    task = load_prompt("stage4_concierge.md")
    results = []
    for group in chunk(checkins, GROUP):
        blocks = []
        for ci in group:
            aid = ci["account_id"]
            acc = accounts_by_id.get(aid, {})
            hist = history_summary(crm.search_history(
                aid, ci["topics_to_cover"] + " follow up commitment"))
            usage = usage_summary(usage_by_acct.get(aid, []))
            blocks.append(_checkin_block(ci, acc, hist, usage, open_tickets_by_acct.get(aid, [])))
        user = f"{task}\n\nCHECK-INS IN THIS BATCH ({len(group)}):\n\n" + "\n\n".join(blocks)
        res = llm.complete(STAGE, TIER, system_prefix(), user, max_tokens=6000)
        by_id = {r.get("checkin_id"): r for r in parse_results(res.json())}
        for ci in group:
            parsed = by_id.get(ci["checkin_id"], {
                "checkin_id": ci["checkin_id"], "account_id": ci["account_id"],
                "meeting_brief": {"goals": [], "risks": [], "talking_points": [],
                                  "follow_ups_carried_forward": []}, "confidence": 0.5})
            parsed["needs_human_review"] = True
            approvals.gate(STAGE, "meeting_brief", ci["checkin_id"], ci["account_id"],
                           parsed, "Meeting brief reviewed by CSM before the call.")
            results.append(parsed)
    return results
