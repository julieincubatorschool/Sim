"""
data.py — load the provided synthetic dataset.

Reads the CSVs in `Synthetic Data_Central Academics/` (read-only) into simple
dict structures the pipeline stages consume. No transformation beyond typing.
"""
from __future__ import annotations

import csv
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent

# Locate the synthetic dataset. It may be bundled inside the repo (self-contained
# clone) or sit alongside the project (original assessment layout). First match wins.
_DATA_CANDIDATES = [
    BASE_DIR / "Synthetic Data_Central Academics",
    BASE_DIR.parent / "Synthetic Data_Central Academics",
]
DATA_DIR = next((p for p in _DATA_CANDIDATES if p.exists()), _DATA_CANDIDATES[0])

# "today" for the simulation, aligned to the dataset's date range.
TODAY = "2026-05-01"


def _read(name: str) -> list[dict]:
    path = DATA_DIR / name
    with path.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def load_all() -> dict[str, list[dict]]:
    return {
        "accounts": _read("accounts.csv"),
        "usage_events": _read("usage_events.csv"),
        "support_tickets": _read("support_tickets.csv"),
        "call_notes": _read("call_notes.csv"),
        "scheduled_checkins": _read("scheduled_checkins.csv"),
        "junior_outputs": _read("junior_outputs.csv"),
        "quality_standards": _read("quality_standards.csv"),
    }


def usage_by_account(usage_events: list[dict]) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for row in usage_events:
        out.setdefault(row["account_id"], []).append(row)
    for rows in out.values():
        rows.sort(key=lambda r: r["event_date"])
    return out


def index_by(rows: list[dict], key: str) -> dict[str, dict]:
    return {r[key]: r for r in rows}
