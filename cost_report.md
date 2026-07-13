# Cost Report — measured from real API runs

Runs measured: **5** (run_01, run_02, run_03, run_04, run_05)
Measured average cost per end-to-end run: **$0.3384**
Cache-read share of input tokens: **0%**

Priced with the assessment Token Math 'Pricing Reference' values so these
numbers map directly onto Submission A.

## Per-stage averages (per call)

| Stage | Tier | Calls | Avg in | Avg cache-read | Avg out | Avg $/call |
|---|---|--:|--:|--:|--:|--:|
| stage1_monitor | haiku | 6 | 3,666 | 0 | 3,734 | $0.02234 |
| stage2_prioritize | sonnet | 5 | 4,483 | 0 | 2,177 | $0.04611 |
| stage3_inbound | sonnet | 10 | 2,411 | 0 | 1,493 | $0.01764 |
| stage4_concierge | sonnet | 10 | 3,398 | 0 | 2,796 | $0.05214 |
| stage5_quality | sonnet | 5 | 3,377 | 0 | 1,999 | $0.04012 |
| stage6_intervention | opus | 10 | 2,605 | 0 | 1,194 | $0.04288 |

## Per-run total cost

| Run | Cost |
|---|--:|
| run_01 | $0.3270 |
| run_02 | $0.3304 |
| run_03 | $0.3604 |
| run_04 | $0.3385 |
| run_05 | $0.3355 |