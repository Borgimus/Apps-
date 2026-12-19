# Rollout decisions · December 18, 2026

The owner approved the revised sequence after the [schedule review](schedule_review.md).
These decisions supersede its proposed dates and assumptions. The [decision log](phase_reviews.csv)
tracks evidence separately. No gate has passed by accepting the plan.

| Review item | Decision and implementation consequence |
|---|---|
| 1. W2 first | Hold expansion until the 20-session checkpoint. If the data are compromised, repair and requalify. If the baseline fails its registered economic criteria, shelve derivatives W3–W14 and W20–W21. A short thesis can continue only as a separately registered independent test. Inconclusive results require more data. Feasibility work can continue without promoting any strategy. |
| 2. Evidence | Operational reviews address data quality and feasibility. Use Holm correction, predeclared sample sizes and an untouched validation period. Never select the best of 19 by rank. |
| 3. Historical screening | Prioritize W3, W4, W6–W8, W10, W11 and W14. Extend the existing five-minute, fixed-panel, long-only protocol under a new version. Record differences from W2. Run short direction proxies separately from borrow eligibility. |
| 4. Capital | Keep W15–W21. Use [Alpaca's current framework](https://alpaca.markets/blog/finra-retires-the-pdt-rule-introducing-alpacas-new-intraday-margin-framework/) and [margin requirements](https://alpaca.markets/support/determine-margin-account). Recheck at rule freeze. No legacy PDT counter as an entry gate. Lack of eligible trades is a feasibility result. |
| 5. VPS | Owner decision on Dec 18. Keep 1 GB and defer resizing. The prior freeze has no confirmed cause. Verify journal retention and clock synchronization before additional capture. Measure host memory pressure and per-service limits separately. Pause research first if W2 is affected. Revisit capacity only with [measured evidence](implementation_schedule.md#operational-acceptance) and separate owner approval. |
| 6. Isolation | Prefer separate market-data-only access when supported. Verify rate limits independently. Otherwise use a bounded sanitized feed from the scanner after a separate integration review. No W2 secrets in shadows. Rehearse concurrent capture bursts and exits. |
| 7. Slack | Reserve Jan 19–22 for review. Every incomplete session moves the dependent gate. Count 20 full sessions in Feb 8–Mar 8 including both endpoints and excluding Feb 15. |
| 8. Execution, data and exceptions | Label Alpaca paper and IEX replay as two simulations. One [Algo Trader Plus plan](https://docs.alpaca.markets/us/docs/about-market-data-api) lists both consolidated US equities and OPRA. Verify entitlements separately and count any cost once. Prior options cohorts include disputed evidence. Require both W2 review and a new options thesis. |

## W2-H1

**December 18, 2026 · Execution reconciliation passed · Transition on HOLD**

Codex reviewed the operator's private revision 1 receipts from exporter
`5e083c62dea8ca481909067c6f701d15045272de` against the earlier session
reports. The private bundles remain on the VPS. Both receipts report matching
broker orders, terminal net-zero quantities by symbol, reconciled ledger
balances, valid digests and an unchanged second import. Both original order
questions are resolved. The canceled partial was accounted for and the extra
attempt terminated without a fill. Keep amounts and receipt digests private.

- Dec 17. Accept the execution reconstruction only. The later flat check does
  not establish the historical closing positions. Keep the date out of full
  session counts unless separate contemporaneous evidence resolves this.
  A fresh snapshot cannot fill the gap.
- Dec 18. The broker snapshot confirmed flatness that same day after the W2
  session. Preserve that first receipt. Neither date supports a full market
  replay.
- Timing reviewed Dec 18. The operator measured entry intent to first exit
  intent from the sealed revisions. Both distributions were consistent with
  a three-second sleep plus processing time in the [runner](../../scripts/stock_paper.py).
  The [engine](../../app/stock_paper/engine.py) checks the 30-minute threshold
  at each poll. The over-threshold counter alone is expected. The diagnostic
  reported no retry legs. Keep the current polling interval. These timestamps
  cannot establish broker acknowledgment, fill latency or slippage.

The technical review of the execution-only handoff is complete. Recommend
owner acceptance with the Dec 17 exclusion. The remaining transition decision
is owner sign-off, targeted by Dec 23. Keep any separate evidence of historical
closeout private. No full-day qualification, deployment or spending decision
has been made. Keep the original sealed receipts unchanged.
