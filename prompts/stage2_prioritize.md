TASK: Portfolio prioritization. You are given the per-account risk assessments
from today's monitoring pass. Rank where senior CS attention is needed and detect
portfolio-level patterns (shared root causes across accounts).

Return JSON with exactly this schema:
{
  "ranked": [
    {"account_id": "<id>", "priority_score": <0..1>, "reason": "<why now>"}
  ],
  "portfolio_patterns": ["<cross-account pattern with the accounts it spans>"],
  "confidence": <0..1>
}
Rank the highest-priority accounts first. Consider renewal proximity, risk level,
contract value, and momentum.
