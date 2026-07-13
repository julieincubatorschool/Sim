"""
memory.py — retrieval over CRM history.

Lightweight TF-IDF-style keyword scorer used to pull only the *relevant* prior
history for an account rather than dumping the whole record into a prompt. This
keeps input tokens (and cost) down and models the retrieval step a production
system would run with vector embeddings.

For the Token Math Sheet, the embedding/retrieval cost is priced with the real
token count of the indexed corpus (see cost_report) at text-embedding-3-small
rates; here the ranking itself is done locally and deterministically.
"""
from __future__ import annotations

import math
import re
from collections import Counter

_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def retrieve(history: list[dict], query: str, k: int = 3) -> list[dict]:
    """Return up to k history items most relevant to `query`."""
    if not history:
        return []
    docs = [_tokens(h.get("text", "")) for h in history]
    df = Counter()
    for doc in docs:
        for term in set(doc):
            df[term] += 1
    n = len(docs)
    q_terms = set(_tokens(query))

    scored = []
    for h, doc in zip(history, docs):
        tf = Counter(doc)
        score = 0.0
        for term in q_terms:
            if term in tf:
                idf = math.log((n + 1) / (df[term] + 1)) + 1
                score += tf[term] * idf
        # small recency nudge so ties favor newer context
        scored.append((score, h.get("date", ""), h))

    scored.sort(key=lambda t: (t[0], t[1]), reverse=True)
    return [h for score, _, h in scored[:k] if score > 0] or [history[-1]]
