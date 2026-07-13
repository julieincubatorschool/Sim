"""
load_env.py — minimal .env loader (no external dependency).

Reads cs-ai-workflow/.env (gitignored) if present and populates os.environ for
any keys not already set. Lets the pipeline pick up ANTHROPIC_API_KEY from a
local file without exposing the value in the shell/session. Existing environment
variables always win.
"""
from __future__ import annotations

import os
from pathlib import Path

ENV_PATH = Path(__file__).resolve().parent / ".env"


def load() -> None:
    if not ENV_PATH.exists():
        return
    for line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        key, val = key.strip(), val.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = val
