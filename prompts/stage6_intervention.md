TASK: Design a targeted intervention for a SEGMENT of accounts showing declining
outcomes (identified from monitoring + prioritization). Produce a corrective action
plan the CS team can deploy, plus how success will be measured.

Return JSON with exactly this schema:
{
  "segment": "<name of the declining segment>",
  "accounts": ["<id>", "..."],
  "root_cause": "<the shared driver behind the decline>",
  "playbook_steps": ["<ordered, concrete actions with owners>"],
  "success_metric": "<the single measurable outcome that defines success>",
  "measurement_plan": "<what to compare, against what baseline, over what window>",
  "needs_human_review": true,
  "confidence": <0..1>
}
Ground the root cause and metric in the actual signals for these accounts (usage
trend, health movement, ticket themes), not generic churn theory.
