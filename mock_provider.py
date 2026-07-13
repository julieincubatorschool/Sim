"""
mock_provider.py — deterministic offline stand-in for the Claude API.

Purpose: let the full pipeline run end-to-end with NO API key (CI, graders
without a key, or a quick smoke test), and still produce defensible token math.
Token counts in --offline mode are measured with the official OpenAI tokenizer
(tiktoken) on the real prompts + real data — which the assessment template
explicitly permits as an alternative to provider usage fields.

The final measured Token Math Sheet uses REAL Anthropic API runs (see llm.py).
The mock only mimics response *shape* so downstream parsing/eval/dashboard work.
"""
from __future__ import annotations

import json
import re

try:
    import tiktoken
    _ENC = tiktoken.get_encoding("cl100k_base")
    def count_tokens(text: str) -> int:
        return len(_ENC.encode(text))
except Exception:  # pragma: no cover
    def count_tokens(text: str) -> int:
        # ~4 chars/token fallback if tiktoken is unavailable
        return max(1, len(text) // 4)


def _find(pattern: str, text: str, default: str = "UNKNOWN") -> str:
    m = re.search(pattern, text)
    return m.group(0) if m else default


def mock_response(stage: str, user_content: str) -> str:
    acct = _find(r"A\d{3}", user_content)
    high = "high" in user_content.lower() or "frustrated" in user_content.lower()
    declining = "declining" in user_content.lower()

    if stage.startswith("stage1"):
        lvl = "high" if declining else ("medium" if "flat" in user_content.lower() else "low")
        return json.dumps({
            "account_id": acct,
            "risk_level": lvl,
            "risk_factors": ["usage declining", "health score dropped"] if declining else ["stable"],
            "opportunities": ["expansion signal"] if "expansion" in user_content.lower() else [],
            "recommended_action": "Schedule proactive outreach and review adoption.",
            "confidence": 0.72,
        })
    if stage.startswith("stage2"):
        return json.dumps({
            "ranked": [{"account_id": acct, "priority_score": 0.9,
                        "reason": "Declining usage near renewal."}],
            "portfolio_patterns": ["Reporting-module adoption drop across mid-market accounts."],
        })
    if stage.startswith("stage3"):
        tkt = _find(r"T\d{3}", user_content, "T000")
        route = "escalate" if high else "scheduled"
        return json.dumps({
            "ticket_id": tkt, "account_id": acct, "route": route,
            "severity": "High" if high else "Medium",
            "drafted_action": "Acknowledge issue, assign owner, set 24h follow-up.",
            "needs_human_review": high,
            "prior_resolution_used": True,
            "rationale": "High-severity, renewal-sensitive." if high else "Routine enablement.",
        })
    if stage.startswith("stage4"):
        chk = _find(r"C\d{3}", user_content, "C000")
        return json.dumps({
            "checkin_id": chk, "account_id": acct,
            "meeting_brief": {
                "goals": ["Confirm value and unblock adoption."],
                "risks": ["Renewal risk from declining usage."],
                "talking_points": ["Recent usage trend", "Open tickets", "Roadmap"],
                "follow_ups_carried_forward": ["Prior call action item still open."],
            },
            "needs_human_review": True,
        })
    if stage.startswith("stage5"):
        out = _find(r"O\d{3}", user_content, "O000")
        vague = "soon" in user_content.lower() or "a lot" in user_content.lower()
        stds = re.findall(r"QS\d{3}", user_content)[:6] or ["QS001", "QS002"]
        standards = [{"id": s, "pass": not (vague and s in ("QS001", "QS004")),
                      "note": "Meets standard." if not vague else "Too vague / generic."}
                     for s in stds]
        overall = all(s["pass"] for s in standards)
        return json.dumps({
            "output_id": out, "account_id": acct, "standards": standards,
            "overall_pass": overall,
            "correction_routing": "author" if not overall else "none",
            "needs_human_review": not overall,
        })
    if stage.startswith("stage6"):
        return json.dumps({
            "segment": "Declining reporting/adoption cluster",
            "accounts": re.findall(r"A\d{3}", user_content)[:8],
            "root_cause": "Reporting-module value not realized; champions disengaging.",
            "playbook_steps": [
                "Targeted re-onboarding webinar for reporting module.",
                "CSM-led adoption audit per account.",
                "Executive value recap tied to renewal dates.",
            ],
            "success_metric": "Reverse weekly active-user decline within 30 days.",
            "measurement_plan": "Compare active_users/key_feature_users vs baseline in 4 weeks.",
            "needs_human_review": True,
        })
    return json.dumps({"note": "unrecognized stage", "stage": stage})
