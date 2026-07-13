# Claude Code Session Log — CS AI Operating System

Source content for the Claude Code Session Log template (Submission C). Paste
these sections into the provided template and share the link (view access).

---

## Tools used
- **Claude Code** (primary): planning, code generation, debugging, running the
  pipeline, browser-based verification of the dashboard.
- **Claude API (Anthropic)** via the `anthropic` Python SDK — the workflow's own
  reasoning calls (Haiku / Sonnet / Opus), with token usage read from response
  `usage` fields.
- **tiktoken** — official tokenizer used to count tokens in `--offline` mode so
  the pipeline is runnable and measurable without an API key.
- **openpyxl** — to fill the Token Math Sheet (Submission A) programmatically.
- **In-app browser** (Claude Code) — to render and visually verify `dashboard.html`.

## Main prompts / prompt summaries given to Claude Code
1. Brainstorm and plan all three submissions; decide build order. → Decided
   **B → A → C** because the Token Math Sheet requires token counts measured from
   the real implementation.
2. Expand Submission B with six requirements: 750-account scalability, $50k
   budget discipline, CRM memory of clients/issues/resolutions, context caching,
   human-in-the-loop, and proactive meeting prep.
3. Add a self-contained simulation UI (stepped stage-by-stage playback, measured
   costs, saved outputs) that graders can open with no server or key.
4. Implement, run end-to-end, debug, and measure.
5. QA pass on the Token Math Sheet: find and fix all cell errors; fill the
   remaining candidate-input areas (Candidate comment column, Cadence Reference
   notes, low-utilization explanation).
6. Reframe the Scenario Analysis around the business case: optimized production
   as the BASE case, a "Raw" scenario to quantify the architecture's ~55% cost
   cut, Stress anchored to raw pricing (batch latency argument), and a Scaled
   (+30% customers) case; link the base-case numbers back onto the template.
7. Brainstorm memory vs. RAG (entity-keyed lexical retrieval vs. vector
   embeddings) and document the design rationale on the assumptions tab.

## Files Claude Code created
- Core: `llm.py`, `data.py`, `crm.py`, `memory.py`, `prefilter.py`,
  `approvals.py`, `mock_provider.py`.
- Stages: `stages/stage_1_monitor.py` … `stage_6_intervention.py`, `stages/common.py`.
- Prompts: `prompts/system_prefix.md` + `stage1..stage6.md`.
- Orchestration & eval: `run_pipeline.py`, `evals.py`, `scale_projection.py`,
  `cost_report.py`, `resolve_approvals.py`, `demo.py`.
- Dashboard: `build_dashboard.py`, `dashboard_template.py`, `serve.py`.
- Docs/config: `README.md`, `requirements.txt`, `.gitignore`, `SESSION_LOG.md`.

## Errors / issues encountered and debugging steps
- **IndentationError in `evals.py`** (stray leading space on the R6 line). Found
  on first run; fixed by aligning the assignment. → resolved.
- **UnicodeEncodeError on Windows console** (`cp1252` can't print `→`). The file
  wrote fine as UTF-8; only `print()` failed. Fixed by replacing arrows with `->`
  in console/markdown output. → resolved.
- **`file://` blocked in the in-app browser.** Worked around with the stdlib
  `serve.py` localhost server to verify the dashboard renders. → resolved.
- Verified end-to-end in `--offline` mode first (no key), so all logic/eval/
  dashboard bugs were caught before spending on live API calls.
- **API key not visible to the tool shell after `setx`.** `setx` only affects
  future processes; the running session didn't inherit it. Added a dependency-free
  `.env` loader (`load_env.py`) so the key loads from a gitignored file at runtime
  without exposing the value. (The file was first saved as `apikey.env`; renamed
  to `.env` without reading its contents.) → resolved.
- **Stage 2 returned empty text on the first live run.** Debugged by inspecting
  `response.content`: `claude-sonnet-5` ran extended thinking by default and spent
  the entire `max_tokens` budget on a `thinking` block (1200 thinking tokens, zero
  text). Fixed by passing `thinking={"type":"disabled"}` for structured JSON
  extraction — also avoids thinking tokens inflating output cost. → resolved.
- **Stage 2 JSON truncated at `max_tokens`.** Ranking 14 accounts + patterns
  exceeded 1200 output tokens. Fixed by raising the stage budget and making
  `llm.complete` truncation-aware (auto-retry with doubled `max_tokens` when
  `stop_reason == "max_tokens"`). → resolved.

- **429 rate-limit errors under concurrency.** First attempt to speed runs up
  with a thread pool immediately hit the key's limit (free tier: 5 requests/min).
  Diagnosed from the 429 body. Two-part fix: (1) set the Anthropic client
  `max_retries=12` so it transparently backs off/honors retry-after; (2)
  **refactored the four high-volume stages to batch multiple items per API call**
  (all flagged accounts in one monitoring call, tickets batched by tier, check-ins
  in groups of 6, all quality reviews in one call). This cut ~48 calls/run to ~9,
  fitting the free-tier cap and cutting a run to ~2 minutes — and batching is a
  legitimate production cost-saver, so it strengthens the efficiency story. Token
  counts remain measured (per-item = batch usage / items). → resolved.

- **Token Math Sheet showed `#NAME?` across ~200 cells in Excel.** Root cause:
  the sheet generator wrote `XLOOKUP` (150 cells) and `TEXTJOIN` (50 cells)
  without the `_xlfn.` prefix Excel stores internally, so Excel couldn't resolve
  the names and the error cascaded through every cost column, the summary block,
  and the Scenario tab. Fixed by replacing all XLOOKUPs with equivalent
  `INDEX`/`MATCH` (compatible everywhere, including Box preview) and rewriting
  TEXTJOIN as `_xlfn.TEXTJOIN`. → resolved.
- **No way to recalculate the fixed formulas locally.** LibreOffice wasn't
  installed and Excel COM automation kept failing (`RPC_E_CALL_REJECTED` /
  VBA_E_IGNORE — a user Excel session held automation busy; orphaned hidden
  instances had to be killed). Fallback: evaluated every formula deterministically
  in Python, verified against an independent hand calculation, baked the results
  into the sheet XML as cached values, and set `fullCalcOnLoad` so Excel
  re-verifies everything on open. → resolved.
- **openpyxl silently dropped the cross-sheet dropdown validations** (Cadence and
  Model columns) on save. Caught via a data-validation count diff against the
  original file; restored by direct XML injection and made the restore automatic
  in the rebuild step so later edits can't regress it. → resolved.

## Verification of live outputs (spot checks)
- A008 meeting brief correctly carried the SSO blocker forward from prior
  call/ticket history and flagged the $240k renewal ~5 weeks out — CRM memory
  continuity confirmed.
- O002 (vague renewal summary) correctly failed QS001/QS002/QS004 and routed to
  escalate. All strict golden evals passed on the live run.

## Major outputs accepted / rejected / revised
- **Accepted**: tiered model routing (Haiku/Sonnet/Opus), the zero-cost
  pre-filter as the budget control, CRM write-back for continuity, stepped-
  playback dashboard.
- **Revised**: made golden content evals `--strict` (live-only) so `--offline`
  runs stay green while live runs still enforce reasoning quality.
- **Design choice**: dashboard renders *saved* run data baked into a single HTML
  file (portable, no key) rather than a live Streamlit app.
- **Revised (scenario framing)**: the measured synthetic total was renamed
  "Test (synthetic measurement)" and kept only as the calibration anchor; the
  optimized production scenario became the BASE case (~$4.6k, ~9%); a "Raw
  (production, no optimizations)" scenario (~$10.3k, ~21%) was added to quantify
  the architecture's ~55% cost cut; Stress was deliberately anchored to raw
  pricing because Batch API turnaround (hours) can be too slow in a renewal
  surge — making ~$26.3k (~53%) the true worst case; and a Scaled (+30%
  customers) case (~$6.0k, ~12%) covers growth. Template headline rows link
  live to the Scenario tab.
- **Revised (kept measured rows intact)**: declined to overwrite the template's
  per-row data with production estimates — the assessment requires row token
  figures measured from real API calls, and the scenario multipliers anchor on
  the measured total (rewriting rows would double-count).
- **Documented (memory vs. RAG)**: the assumptions tab now explains why retrieval
  is entity-keyed + lexical (TF-IDF) rather than vector RAG — we always know
  which account, so we rank dozens of snippets, not millions ($0, no vector-DB
  infra, deterministic); structured fields like renewal dates and severities are
  read exactly (embeddings are notoriously imprecise with dates/numbers); the
  write-back of resolutions makes it memory, not read-only RAG; and retrieval is
  still priced at real embedding rates so a hybrid-search upgrade is pre-budgeted.

## Measured results (5 live end-to-end runs)
- **Measured average cost per end-to-end run: $0.3384** (run totals $0.327–$0.360).
- Per-stage avg cost/call (Token Math Pricing Reference values): monitoring
  (Haiku) $0.022, prioritization (Sonnet) $0.046, inbound (Sonnet/Haiku) $0.018,
  concierge (Sonnet) $0.052, quality (Sonnet) $0.040, intervention (Opus) $0.043.
- All 5 runs passed all 12 eval checks (0 required failures), including the strict
  golden content checks.
- Token Math Sheet scenarios (all anchored to the measured $650.56/yr synthetic
  test total, 1.3% of $50k): BASE case (optimized production, ~12x context,
  caching + Batch API + tightened retries) ~$4.6k (9.3%); Raw (same workload,
  no optimizations) ~$10.3k (20.6%); Scaled (+30% customers) ~$6.0k (12.1%);
  Stress (raw pricing, renewal surge) ~$26.3k (52.7%) — the true worst case
  still under 53% of budget.

## Final notes — how Claude Code shaped the implementation
- Claude Code drove the whole build: it planned the B→A→C sequencing (recognizing
  the token sheet must be fed by measured runs), designed the tiered architecture
  and three cross-cutting layers, wrote all modules, and ran/debugged live.
- The most valuable Claude Code moments were diagnostic: reading raw `response.content`
  to discover Sonnet-5's default thinking was eating the token budget, and reading
  the 429 body to identify the free-tier 5 RPM cap — then proposing batching as a fix
  that both solved the limit and improved the cost design.
- It kept discipline on the budget narrative: rather than inflating rows to hit
  $50k, it reported the honest measured base and used the Scenario tab to show the
  real production envelope.
- A follow-up QA session root-caused the sheet's ~200 `#NAME?` errors to missing
  `_xlfn.` prefixes (a subtle xlsx internals detail), repaired them without
  touching any measured data, and pushed back where the fix would have been wrong
  — e.g. keeping measured rows instead of overwriting them with production
  estimates, and wording the retrieval-accuracy claim so it is airtight
  (exact structured-field reads, not a blanket "100% accurate retrieval").

## Other AI tools used
- None beyond Claude Code and the Claude API calls the workflow itself makes.
  (tiktoken is an offline tokenizer library, not an AI model.)
