# Scale Projection — 750-account daily monitoring

Generated 750 synthetic accounts (perturbed from the real 18, ~22% at-risk)
and ran all of them through the **zero-cost deterministic pre-filter**.

## Fan-in (the budget control)
- Accounts scanned (rules only, no tokens): **750**
- Flagged for a full LLM pass: **370**  -> fan-in **49%**
- Skipped (no material change): **380**

## Measured per-run cost (Stage 1 monitoring, from real API runs)
- Avg input tokens/run: 314 (cache-read 0)
- Avg output tokens/run: 320
- Cost per LLM monitoring pass (Haiku, sheet pricing): **$0.001914**

## Annual projection (daily scan, 260 business days)
- With pre-filter: 96,200 LLM calls/yr -> **$184.13/yr**
- Naive (every account every day): 195,000 calls -> $373.23/yr
- **Pre-filter saves $189.10/yr** on the highest-volume path.

Because monitoring is stateless per account, this path is also trivially
parallelizable and Batch-API eligible (a further ~50% on non-urgent scans).
