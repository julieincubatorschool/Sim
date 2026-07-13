"""
llm.py — Anthropic client wrapper for the customer-success workflow.

Responsibilities:
  * Model routing (tier -> concrete model id).
  * Prompt caching: marks the shared system/context prefix as a cache breakpoint
    so it bills at cache-read rates (10% of input) on repeated calls.
  * Usage logging: reads real token counts from response.usage (input,
    cache_read, cache_write, output) and appends one row per call to
    logs/token_usage.csv.
  * Cost: priced with the SAME values as the assessment's Token Math
    "Pricing Reference" tab, so Submission B numbers map 1:1 onto Submission A.
  * Robust JSON parsing with one automatic retry on malformed output.

Token counts are MEASURED, never estimated — they come straight from the
provider's usage fields on each response.
"""
from __future__ import annotations

import csv
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

try:
    import anthropic
except ImportError as e:  # pragma: no cover
    raise SystemExit("Please `pip install anthropic` (see requirements.txt).") from e

BASE_DIR = Path(__file__).resolve().parent
LOG_PATH = BASE_DIR / "logs" / "token_usage.csv"

# ---------------------------------------------------------------------------
# Model routing.
# We call real, currently-available Claude models. For COSTING we map each to
# the corresponding row on the assessment Pricing Reference tab so Submission B
# and Submission A are internally consistent. (Token *counts* are model-family
# stable; the sheet's prices are what we cost against.)
# ---------------------------------------------------------------------------
TIER_TO_MODEL = {
    "haiku": "claude-haiku-4-5",
    "sonnet": "claude-sonnet-5",
    "opus": "claude-opus-4-8",
}

# Sheet "Pricing Reference" tab, USD per 1,000,000 tokens.
# cache_read = 10% of input (Anthropic cache-read shorthand, per the sheet).
# cache_write = 125% of input (Anthropic 5-minute cache-write pricing).
SHEET_PRICING = {
    "haiku":  {"sheet_model": "Claude Haiku 4.5", "in": 1.0, "out": 5.0,  "cache_read": 0.10, "cache_write": 1.25},
    "sonnet": {"sheet_model": "Claude Sonnet 4.6", "in": 3.0, "out": 15.0, "cache_read": 0.30, "cache_write": 3.75},
    "opus":   {"sheet_model": "Claude Opus 4.7",  "in": 5.0, "out": 25.0, "cache_read": 0.50, "cache_write": 6.25},
}
# Embeddings (memory/retrieval) — OpenAI text-embedding-3-small, input-only.
EMBED_PRICE_PER_1M = 0.02


@dataclass
class CallResult:
    text: str
    tier: str
    model: str
    input_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    output_tokens: int
    cost_usd: float
    raw: Any = field(default=None, repr=False)

    def json(self) -> dict:
        return _extract_json(self.text)


def _price_call(tier: str, input_tokens: int, cache_read: int, cache_write: int, output_tokens: int) -> float:
    p = SHEET_PRICING[tier]
    return (
        input_tokens * p["in"]
        + cache_read * p["in"] * p["cache_read"]
        + cache_write * p["in"] * p["cache_write"]
        + output_tokens * p["out"]
    ) / 1_000_000


def _extract_json(text: str) -> dict:
    """Pull the first JSON object out of a model response (tolerates code fences)."""
    fenced = re.search(r"```(?:json)?\s*(\{.*?\})\s*```", text, re.DOTALL)
    candidate = fenced.group(1) if fenced else text
    start = candidate.find("{")
    end = candidate.rfind("}")
    if start == -1 or end == -1:
        raise ValueError(f"No JSON object found in response: {text[:200]!r}")
    return json.loads(candidate[start : end + 1])


class LLM:
    def __init__(self, run_id: str = "run", offline: bool = False):
        self.run_id = run_id
        self.offline = offline
        self._log_lock = threading.Lock()  # serialize CSV writes across worker threads
        self._client = None
        if not offline:
            key = os.environ.get("ANTHROPIC_API_KEY")
            if not key:
                raise SystemExit(
                    "ANTHROPIC_API_KEY is not set. Set it, or run with --offline "
                    "to use the deterministic mock provider."
                )
            # High max_retries so the SDK transparently backs off on 429/529
            # (honoring retry-after) instead of crashing on rate limits.
            self._client = anthropic.Anthropic(api_key=key, max_retries=12)
        LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
        if not LOG_PATH.exists():
            with LOG_PATH.open("w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(
                    ["run_id", "stage", "tier", "model", "input_tokens",
                     "cache_read_tokens", "cache_write_tokens", "output_tokens", "cost_usd"]
                )

    def complete(
        self,
        stage: str,
        tier: str,
        system_prefix: str,
        user_content: str,
        max_tokens: int = 900,
        cache_prefix: bool = True,
        want_json: bool = True,
    ) -> CallResult:
        """One model call. `system_prefix` is the cacheable shared context."""
        if self.offline:
            return self._mock(stage, tier, system_prefix, user_content, want_json)

        model = TIER_TO_MODEL[tier]
        system_blocks = [{"type": "text", "text": system_prefix}]
        if cache_prefix:
            system_blocks[0]["cache_control"] = {"type": "ephemeral"}

        last_err = None
        cur_max = max_tokens
        for attempt in range(3):
            nudge = "" if attempt == 0 else "\n\nReturn ONLY valid JSON, no prose."
            resp = self._client.messages.create(
                model=model,
                max_tokens=cur_max,
                system=system_blocks,
                messages=[{"role": "user", "content": user_content + nudge}],
                # Structured JSON extraction: disable extended thinking so the whole
                # token budget goes to the answer (and thinking tokens don't inflate cost).
                thinking={"type": "disabled"},
            )
            # If the answer was cut off, retry with a bigger budget.
            if want_json and resp.stop_reason == "max_tokens":
                cur_max = min(cur_max * 2, 8000)
            u = resp.usage
            result = CallResult(
                text="".join(b.text for b in resp.content if b.type == "text"),
                tier=tier, model=model,
                input_tokens=u.input_tokens,
                cache_read_tokens=getattr(u, "cache_read_input_tokens", 0) or 0,
                cache_write_tokens=getattr(u, "cache_creation_input_tokens", 0) or 0,
                output_tokens=u.output_tokens,
                cost_usd=0.0,
                raw=resp,
            )
            result.cost_usd = _price_call(
                tier, result.input_tokens, result.cache_read_tokens,
                result.cache_write_tokens, result.output_tokens,
            )
            self._log(stage, result)
            if not want_json:
                return result
            try:
                _extract_json(result.text)
                return result
            except (ValueError, json.JSONDecodeError) as e:
                last_err = e
                continue
        raise ValueError(f"[{stage}] model did not return valid JSON after retry: {last_err}")

    def _log(self, stage: str, r: CallResult) -> None:
        with self._log_lock, LOG_PATH.open("a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(
                [self.run_id, stage, r.tier, r.model, r.input_tokens,
                 r.cache_read_tokens, r.cache_write_tokens, r.output_tokens,
                 round(r.cost_usd, 8)]
            )

    # ------------------------------------------------------------------
    # Offline mock provider: deterministic, no API/key. Token counts are
    # measured with tiktoken on the REAL prompts+data so --offline runs still
    # produce defensible token math (per the template's "official tokenizer"
    # allowance). Used for CI / no-key demos, not for the final measured sheet.
    # ------------------------------------------------------------------
    def _mock(self, stage, tier, system_prefix, user_content, want_json) -> CallResult:
        from mock_provider import mock_response, count_tokens
        text = mock_response(stage, user_content) if want_json else "OK"
        in_tok = count_tokens(system_prefix + user_content)
        out_tok = count_tokens(text)
        r = CallResult(
            text=text, tier=tier, model=TIER_TO_MODEL[tier] + "-mock",
            input_tokens=in_tok, cache_read_tokens=0, cache_write_tokens=0,
            output_tokens=out_tok, cost_usd=0.0,
        )
        r.cost_usd = _price_call(tier, in_tok, 0, 0, out_tok)
        self._log(stage, r)
        time.sleep(0.005)
        return r


def embed_cost(text_tokens: int) -> float:
    """Cost of embedding `text_tokens` with text-embedding-3-small."""
    return text_tokens * EMBED_PRICE_PER_1M / 1_000_000
