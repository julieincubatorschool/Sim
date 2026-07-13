"""
resolve_approvals.py — simulate the human side of the human-in-the-loop queue.

Reads approvals/pending.jsonl and applies a simple reviewer policy so the demo
shows the full correction loop: most items are approved; customer-facing drafts
with low confidence are marked 'revised' (in production this would trigger a
bounded regeneration). Writes approvals/resolved.jsonl and prints a summary.

Usage:  python resolve_approvals.py
"""
from __future__ import annotations

import json
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
PENDING = BASE_DIR / "approvals" / "pending.jsonl"
RESOLVED = BASE_DIR / "approvals" / "resolved.jsonl"


def main() -> None:
    if not PENDING.exists():
        print("No pending approvals. Run the pipeline first.")
        return
    items = [json.loads(l) for l in PENDING.read_text(encoding="utf-8").splitlines() if l.strip()]
    approved = revised = 0
    out = []
    for it in items:
        conf = float(it.get("payload", {}).get("confidence", 1.0) or 1.0)
        if it["kind"] in ("ticket_action", "meeting_brief") and conf < 0.7:
            it["status"] = "revised"
            it["reviewer_note"] = "Edited for specificity; regenerate with reviewer guidance."
            revised += 1
        else:
            it["status"] = "approved"
            it["reviewer_note"] = "Approved as drafted."
            approved += 1
        out.append(it)
    RESOLVED.write_text("\n".join(json.dumps(o) for o in out), encoding="utf-8")
    print(f"Resolved {len(out)} items: {approved} approved, {revised} revised "
          f"-> {RESOLVED.name}")


if __name__ == "__main__":
    main()
