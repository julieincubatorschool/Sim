TASK: Daily account-health review. You are given a BATCH of accounts the pre-filter
flagged as materially changed. Assess each account's risk and opportunity from its
profile, recent usage trend, and relevant CRM history.

Return a SINGLE JSON object of this exact shape:
{
  "results": [
    {
      "account_id": "<id>",
      "risk_level": "low" | "medium" | "high",
      "risk_factors": ["..."],
      "opportunities": ["..."],
      "recommended_action": "<one concrete next step with owner and timing>",
      "confidence": <0..1>
    }
  ]
}
Include exactly one results element per account in the batch, in the same order.
