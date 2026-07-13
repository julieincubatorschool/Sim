"""
approvals.py — L3 Human-in-the-loop queue.

Nothing customer-facing "sends" autonomously. Any output that is customer-facing,
a High-severity escalation, an intervention plan, or low-confidence is routed
here as `needs_human_review`. resolve_approvals.py simulates the human decision
(approve / edit) and, on edit, the pipeline can regenerate. This mirrors the
assessment's routing (resolution / follow-up / escalation) and safety framing.
"""
from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
QUEUE_PATH = BASE_DIR / "approvals" / "pending.jsonl"

# gating thresholds
LOW_CONFIDENCE = 0.6


class Approvals:
    def __init__(self, run_id: str):
        self.run_id = run_id
        self.items: list[dict] = []

    def gate(self, stage: str, kind: str, ref_id: str, account_id: str,
             payload: dict, reason: str) -> dict:
        """Register an item that requires human review. Returns queue entry."""
        entry = {
            "run_id": self.run_id, "stage": stage, "kind": kind,
            "ref_id": ref_id, "account_id": account_id, "reason": reason,
            "status": "needs_human_review", "payload": payload,
        }
        self.items.append(entry)
        return entry

    @staticmethod
    def should_gate(kind: str, severity: str = "", confidence: float = 1.0,
                    customer_facing: bool = False) -> tuple[bool, str]:
        if kind == "intervention":
            return True, "Interventions always require sign-off before deploy."
        if severity.lower() == "high":
            return True, "High-severity escalation requires human approval."
        if customer_facing:
            return True, "Customer-facing content requires human approval before send."
        if confidence < LOW_CONFIDENCE:
            return True, f"Low model confidence ({confidence:.2f})."
        return False, ""

    def flush(self) -> Path:
        QUEUE_PATH.parent.mkdir(parents=True, exist_ok=True)
        with QUEUE_PATH.open("w", encoding="utf-8") as f:
            for item in self.items:
                f.write(json.dumps(item) + "\n")
        return QUEUE_PATH
