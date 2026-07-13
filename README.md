# Customer Success Operating System — Workflow Simulation

An end-to-end, runnable simulation of an AI system that handles core operational
work for a B2B SaaS customer-success function at scale (~750 accounts) within a
fixed **$50,000/year token budget**. It runs on the provided synthetic dataset,
makes real (measured) Claude API calls, logs token usage by stage, and renders a
self-contained dashboard of the whole run.

> Submission B of the assessment. Token math (Submission A) is derived from the
> measured numbers this project produces (`cost_report.md`, `logs/token_usage.csv`).

## Measured results (5 live runs)

- **Measured average cost per end-to-end run: $0.3384** (run totals $0.327–$0.360).
- All 5 runs passed all 12 eval checks (0 required failures), including strict golden checks.
- Per-stage avg cost/call: monitoring (Haiku) $0.022 · prioritization (Sonnet) $0.046 ·
  inbound $0.018 · concierge (Sonnet) $0.052 · quality (Sonnet) $0.040 · intervention (Opus) $0.043.
- Requests are **batched** (≈9 calls/run instead of ~48) — a real cost saver that also fits
  a free-tier 5 req/min key. Token counts stay measured (per-item = batch usage ÷ items).
- Annual @750 accounts: base (measured on the small synthetic data) ~$650/yr; a
  production-representative scenario (~12× real context) ~$10.3k/yr (~21% of $50k budget).
  See `cost_report.md` and the Token Math Sheet.

---

## Quick start

```bash
# from the repo root
pip install -r requirements.txt

# Option A — real Anthropic API calls (measured tokens & cost).
# Set your key as an env var, OR create a .env file containing:  ANTHROPIC_API_KEY=sk-ant-...
export ANTHROPIC_API_KEY=sk-ant-...        # Windows PowerShell: $env:ANTHROPIC_API_KEY="sk-ant-..."
python run_pipeline.py --run-id run_01

# Option B — no API key (deterministic mock; tokens counted with tiktoken)
python run_pipeline.py --run-id run_01 --offline

# Build the dashboard from a run, then open it (no server needed)
python build_dashboard.py --run-id run_01
#   -> open dashboard.html in any browser (data is baked in)
```

Reproduce the full deliverable (5 runs + reports + dashboard):

```bash
python demo.py            # runs the pipeline 5x, scale projection, cost report, dashboard
```

---

## What it does — the operating scope

Six workflow stages, wrapped by three cross-cutting layers.

| # | Stage | Model tier | Output |
|---|---|---|---|
| 1 | **Account monitoring** | Haiku | Per-account risk/opportunity assessment. Runs only on pre-filtered accounts. |
| 2 | **Prioritization** | Sonnet | Ranked attention list + cross-account portfolio patterns. |
| 3 | **Inbound issue handling** | Haiku → Sonnet (High) | Routes each ticket to immediate / scheduled / escalate, drafts the action, reuses prior CRM resolutions. |
| 4 | **Proactive meeting concierge** | Sonnet | Before each scheduled check-in, assembles a prep brief from health, usage, open tickets, and prior-call follow-ups. |
| 5 | **Output quality review** | Sonnet | Scores drafts against tagged quality standards; routes corrections. |
| 6 | **Targeted intervention** | Opus | Designs a corrective playbook + success metric for a declining segment. |

### Cross-cutting layers

- **L1 — Memory / simulated CRM** (`crm.py`, `crm_store.json`): the system of
  record, seeded from call notes + tickets. Stages retrieve relevant history
  (`memory.py`) and **write resolutions back**, giving continuity across runs.
- **L2 — Context caching** (`llm.py`): the shared system prefix (role + quality
  standards + playbook) is marked as an Anthropic cache breakpoint, billing at
  ~10% of input on repeated calls. Cache-read tokens are logged separately.
- **L3 — Human-in-the-loop** (`approvals.py`, `resolve_approvals.py`): nothing
  customer-facing sends autonomously. Customer-facing drafts, High-severity
  escalations, interventions, and low-confidence outputs are gated for review.

---

## Scalability & budget (the core design claim)

The daily monitoring scan is the only high-volume path (750 accounts × 260
business days ≈ 195k runs/yr). Two controls keep it cheap:

1. **Deterministic pre-filter** (`prefilter.py`, zero LLM cost): rules over
   usage/health/ticket deltas flag only accounts that *materially changed*; only
   those get an LLM pass.
2. **Cheap model + caching** on that path (Haiku + cached prefix).

`python scale_projection.py` generates 750 synthetic accounts, runs them through
the free pre-filter, and projects the annual scan cost from the **measured**
per-run token averages. See `outputs/scale_projection.md`.

Result: even at full scale the workload lands well under $50k/yr — the design
optimizes for efficiency, not budget consumption.

---

## Evaluation & reliability

`evals.py` runs automatically at the end of every pipeline run (non-zero exit on
failure). Checks include:

- **Structural**: every stage output is schema-valid JSON.
- **Routing sanity**: High severity is never routed "immediate"; renewal < 45
  days forces scheduled/escalate.
- **Gating**: every escalation / customer-facing / intervention item is gated to
  the human queue.
- **Memory continuity**: the concierge consulted CRM memory and carried prior
  follow-ups forward.
- **Golden content** (strict on live runs): the vague renewal summary (O002)
  fails QS001/QS004; the A008 brief carries the SSO follow-up forward; A017
  (no champion, negative NPS) is rated high risk.

Malformed model JSON is retried once automatically (`llm.py`).

---

## Outputs & artifacts

```
outputs/run_XX/           per-run stage JSON, escalations.md, approvals, CRM log
outputs/simulation_data.json  consolidated data baked into the dashboard
outputs/scale_projection.md   750-account fan-in + projected cost
logs/token_usage.csv          one row per API call: input/cache/output tokens + cost
cost_report.md                per-stage measured averages + avg cost per run
dashboard.html                self-contained stepped-playback simulation UI
approvals/pending.jsonl        human-in-the-loop queue
```

## Project layout

```
run_pipeline.py     single entry point (stages 1–6 + prefilter + evals)
llm.py              Anthropic wrapper: routing, caching, usage logging, retry
data.py             load the synthetic CSVs
prefilter.py        zero-cost scan filter (scalability/budget control)
crm.py / memory.py  L1 simulated CRM + retrieval
approvals.py        L3 human-in-the-loop queue
stages/             stage_1_monitor … stage_6_intervention
prompts/            prompt templates (one per stage + shared system prefix)
evals.py            reliability + golden-content checks
scale_projection.py 750-account scalability proof
cost_report.py      measured cost aggregation
build_dashboard.py  + dashboard_template.py  -> dashboard.html
demo.py             one command: 5 runs + projection + report + dashboard
serve.py            optional localhost server for the dashboard
```

## Notes & limitations

- The demo runs on 18 real accounts; 750-scale behavior is *projected* from
  measured per-run costs (see `scale_projection.py`), not run live, to respect
  the budget.
- Embeddings retrieval is implemented locally (TF-IDF) and deterministic; the
  Token Math Sheet prices the retrieval step at `text-embedding-3-small` rates
  on the real corpus token count.
- Model IDs are the current Claude models; costs are computed with the
  assessment's Pricing Reference values so Submission B and A stay consistent.
- Not production software: no real CRM/CRM-write persistence beyond the local
  JSON, no auth, no live sending. It is a faithful workflow simulation.
```
