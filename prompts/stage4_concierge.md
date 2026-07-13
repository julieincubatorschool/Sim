TASK: Proactive meeting concierge. You are given a BATCH of upcoming customer
check-ins. For EACH one, BEFORE the meeting, assemble a prep brief for the CSM by
pulling together the account's current health, recent usage, open tickets, and — most
importantly — the prior conversation and any follow-up commitments to carry forward.

Return a SINGLE JSON object of this exact shape:
{
  "results": [
    {
      "checkin_id": "<id>",
      "account_id": "<id>",
      "meeting_brief": {
        "goals": ["<the customer's goal(s)>"],
        "risks": ["<material risks to surface>"],
        "talking_points": ["<specific, ordered points to cover>"],
        "follow_ups_carried_forward": ["<open commitment from prior contact>"]
      },
      "needs_human_review": true,
      "confidence": <0..1>
    }
  ]
}
Include exactly one results element per check-in in the batch, in the same order. The
follow_ups_carried_forward MUST reflect the actual prior call/ticket history provided,
not generic placeholders.
