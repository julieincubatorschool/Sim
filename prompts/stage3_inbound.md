TASK: Handle a BATCH of inbound support issues routed from the frontline team. For
EACH ticket, decide how to route it and draft the immediate action. Use the account's
prior CRM history — if a similar issue was resolved before, reuse that resolution path.

ROUTING RULES
- "immediate": can be resolved now with a concrete action (enablement, how-to, quick fix).
- "scheduled": needs follow-up work but is not urgent; set a follow-up commitment.
- "escalate": urgent, specialist, or high-severity/renewal-threatening; route to a named path.
High severity or renewal within 45 days must NOT be "immediate" only — schedule or escalate.

Return a SINGLE JSON object of this exact shape:
{
  "results": [
    {
      "ticket_id": "<id>",
      "account_id": "<id>",
      "route": "immediate" | "scheduled" | "escalate",
      "severity": "Low" | "Medium" | "High",
      "drafted_action": "<customer-facing or internal next step, with owner + timing>",
      "prior_resolution_used": <true|false>,
      "needs_human_review": <true|false>,
      "rationale": "<one line>",
      "confidence": <0..1>
    }
  ]
}
Include exactly one results element per ticket in the batch, in the same order.
