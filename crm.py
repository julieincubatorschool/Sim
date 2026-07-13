"""
crm.py — L1 Memory layer: a simulated CRM / system-of-record.

This stands in for the real CRM the production system would call. It is seeded
from the provided call_notes + support_tickets so every account carries prior
context and, crucially, *how past issues were resolved*. Stages read history
from it and write resolutions back to it, giving the workflow continuity across
runs (a churn issue resolved this week is remembered next week).

Simulated API:
  get_account(id)                -> full record
  search_history(id, query)      -> relevance-ranked history snippets (memory.py)
  write_resolution(id, issue, resolution, stage)  -> persist an outcome
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import data

BASE_DIR = Path(__file__).resolve().parent
STORE_PATH = BASE_DIR / "crm_store.json"


def seed_store(overwrite: bool = False) -> dict:
    """Build crm_store.json from the synthetic dataset if it does not exist."""
    if STORE_PATH.exists() and not overwrite:
        return load_store()

    d = data.load_all()
    accounts = data.index_by(d["accounts"], "account_id")
    store: dict[str, dict] = {}
    for acc_id, acc in accounts.items():
        store[acc_id] = {
            "account_id": acc_id,
            "account_name": acc["account_name"],
            "segment": acc["segment"],
            "csm_owner": acc["csm_owner"],
            "renewal_date": acc["renewal_date"],
            "notes": acc["notes"],
            "history": [],       # prior calls + tickets (memory corpus)
            "resolutions": [],   # outcomes written back by the pipeline
        }

    for note in d["call_notes"]:
        aid = note["account_id"]
        if aid in store:
            store[aid]["history"].append({
                "type": "call_note", "date": note["call_date"],
                "text": f"{note['summary']}. Goal: {note['customer_goal']}. "
                        f"Blocker: {note['risk_or_blocker']}. "
                        f"Follow-up: {note['follow_up_items']}.",
                "open_follow_up": note["follow_up_items"],
            })
    for t in d["support_tickets"]:
        aid = t["account_id"]
        if aid in store:
            store[aid]["history"].append({
                "type": "ticket", "date": t["date_received"],
                "text": f"[{t['severity']}] {t['issue_summary']} "
                        f"(sentiment: {t['customer_sentiment']}). {t['frontline_notes']}.",
                "status": t["current_status"],
            })
    for rec in store.values():
        rec["history"].sort(key=lambda h: h["date"])

    save_store(store)
    return store


def load_store() -> dict:
    with STORE_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def save_store(store: dict) -> None:
    with STORE_PATH.open("w", encoding="utf-8") as f:
        json.dump(store, f, indent=2)


class CRM:
    """In-memory view over the store with simulated read/write API + call log."""

    def __init__(self):
        self.store = seed_store()
        self.access_log: list[dict] = []  # for the dashboard's memory panel

    def get_account(self, account_id: str) -> dict:
        self.access_log.append({"op": "get_account", "account_id": account_id})
        return self.store.get(account_id, {})

    def search_history(self, account_id: str, query: str, k: int = 3) -> list[dict]:
        import memory
        rec = self.store.get(account_id, {})
        hits = memory.retrieve(rec.get("history", []), query, k=k)
        self.access_log.append({
            "op": "search_history", "account_id": account_id,
            "query": query, "hits": len(hits),
        })
        return hits

    def write_resolution(self, account_id: str, issue: str, resolution: str, stage: str) -> None:
        rec = self.store.get(account_id)
        if not rec:
            return
        entry = {
            "issue": issue, "resolution": resolution, "stage": stage,
            "written_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        rec["resolutions"].append(entry)
        self.access_log.append({
            "op": "write_resolution", "account_id": account_id,
            "issue": issue[:80], "stage": stage,
        })

    def persist(self) -> None:
        save_store(self.store)
