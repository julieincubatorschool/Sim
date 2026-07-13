"""Shared helpers for the workflow stages: prompt loading + parallel execution."""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"

# Per-item stage work is stateless per account/ticket/check-in/output, so it runs
# concurrently. The Anthropic client is thread-safe; llm.py serializes CSV logging.
MAX_WORKERS = 2


def parallel_map(fn, items, workers: int = MAX_WORKERS):
    """Apply fn to items concurrently, preserving input order."""
    items = list(items)
    if not items:
        return []
    with ThreadPoolExecutor(max_workers=min(workers, len(items))) as ex:
        return list(ex.map(fn, items))


def chunk(items, size):
    """Yield consecutive chunks of `items` of length <= size."""
    items = list(items)
    for i in range(0, len(items), size):
        yield items[i:i + size]


def parse_results(res_json) -> list[dict]:
    """Pull the results array out of a batched-call response object."""
    if isinstance(res_json, dict):
        return res_json.get("results", [])
    return res_json if isinstance(res_json, list) else []


@lru_cache(maxsize=None)
def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


@lru_cache(maxsize=1)
def system_prefix() -> str:
    """The stable, cacheable shared context reused across every stage call."""
    return load_prompt("system_prefix.md")


def account_summary(acc: dict) -> str:
    """Compact, deterministic account profile line for prompts."""
    return (
        f"Account {acc['account_id']} ({acc['account_name']}, {acc['segment']}). "
        f"Contract ${acc['contract_value']}, renewal {acc['renewal_date']}, "
        f"CSM {acc['csm_owner']}. Health {acc['previous_health_score']}->"
        f"{acc['current_health_score']}, usage trend {acc['product_usage_trend']}, "
        f"tickets(30d) {acc['support_ticket_count_30d']}, NPS {acc['nps_score']}, "
        f"expansion signal {acc['expansion_signal']}. Notes: {acc['notes']}."
    )


def usage_summary(rows: list[dict]) -> str:
    if not rows:
        return "No recent usage events."
    parts = [
        f"{r['event_date']}: active={r['active_users']}, "
        f"power={r['key_feature_users']}, trend={r['usage_trend']}"
        for r in rows
    ]
    return "Recent usage — " + "; ".join(parts)


def history_summary(hits: list[dict]) -> str:
    if not hits:
        return "No relevant prior history."
    return "Relevant CRM history — " + " | ".join(
        f"({h.get('date','?')}) {h.get('text','')}" for h in hits
    )
