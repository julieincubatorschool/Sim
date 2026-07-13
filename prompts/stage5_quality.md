TASK: Quality review of a BATCH of customer-facing or account-management drafts. For
EACH draft, score every quality standard it is tagged with pass/fail with a short
reason, decide overall pass, and route corrections.

Return a SINGLE JSON object of this exact shape:
{
  "results": [
    {
      "output_id": "<id>",
      "account_id": "<id>",
      "standards": [ {"id": "QS0xx", "pass": <true|false>, "note": "<why>"} ],
      "overall_pass": <true|false>,
      "correction_routing": "none" | "author" | "escalate",
      "needs_human_review": <true|false>,
      "confidence": <0..1>
    }
  ]
}
Include exactly one results element per draft in the batch, in the same order. Be
strict: vague reassurance, generic advice, missing owner/timing, or overstated risk
should FAIL the relevant standard. Failed drafts route to "author"; if a draft
materially misstates risk on a high-value account, route "escalate".
