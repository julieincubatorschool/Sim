"""
prefilter.py — deterministic, zero-LLM scan filter.

This is the primary budget/scalability control. At 750 accounts x 260 business
days the daily monitoring scan would be ~195k LLM calls/year if every account
got a full pass. Instead a cheap rule engine flags only accounts that MATERIALLY
changed since the last scan; only those get a Haiku LLM pass. Everything here is
plain arithmetic on the usage/health signals — no tokens, no cost.

Returns (flagged_accounts, reasons) so the pipeline and the scale projection can
both report the fan-in ratio.
"""
from __future__ import annotations


def _int(v, default=0):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return default


def account_changed(account: dict, usage_rows: list[dict]) -> tuple[bool, list[str]]:
    """Rule engine. True => needs a full LLM monitoring pass this scan."""
    reasons: list[str] = []

    health = _int(account.get("current_health_score"))
    prev = _int(account.get("previous_health_score"))
    if prev and (prev - health) >= 5:
        reasons.append(f"health dropped {prev}->{health}")

    if account.get("product_usage_trend") == "declining":
        reasons.append("usage trend declining")

    if _int(account.get("support_ticket_count_30d")) >= 5:
        reasons.append(f"ticket spike ({account.get('support_ticket_count_30d')}/30d)")

    if _int(account.get("nps_score"), 10) <= 4:
        reasons.append(f"low NPS ({account.get('nps_score')})")

    if account.get("expansion_signal") == "high":
        reasons.append("high expansion signal")

    # usage slope over the observed weeks
    if len(usage_rows) >= 2:
        first = _int(usage_rows[0].get("active_users"))
        last = _int(usage_rows[-1].get("active_users"))
        if first and (first - last) / max(first, 1) >= 0.10:
            reasons.append(f"active users -{round((first-last)/first*100)}%")

    return (len(reasons) > 0, reasons)


def filter_portfolio(accounts: list[dict], usage_by_acct: dict[str, list[dict]]):
    """Split a portfolio into (flagged, skipped). flagged = needs LLM pass."""
    flagged, skipped = [], []
    for acc in accounts:
        changed, reasons = account_changed(acc, usage_by_acct.get(acc["account_id"], []))
        record = {"account_id": acc["account_id"], "reasons": reasons}
        (flagged if changed else skipped).append(record if changed else acc["account_id"])
    return flagged, skipped
