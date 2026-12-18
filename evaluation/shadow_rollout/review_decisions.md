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
| 5. VPS | Prefer 2 GB before new capture. Check actual cgroup limits too. The lab installer sets MemorySwapMax=0, so host swap alone cannot solve a unit limit. Verify persistent journal retention and synchronized time before capture. Rehearse with bounded memory and pause if headroom fails. Resize, billing and system changes are separate operator steps. The cause of the prior freeze is unconfirmed. |
| 6. Isolation | Prefer separate market-data-only access when supported. Verify rate limits independently. Otherwise use a bounded sanitized feed from the scanner after a separate integration review. No W2 secrets in shadows. Rehearse concurrent capture bursts and exits. |
| 7. Slack | Reserve Jan 19–22 for review. Every incomplete session moves the dependent gate. Count 20 full sessions in Feb 8–Mar 8 including both endpoints and excluding Feb 15. |
| 8. Execution, data and exceptions | Label Alpaca paper and IEX replay as two simulations. One [Algo Trader Plus plan](https://docs.alpaca.markets/us/docs/about-market-data-api) lists both consolidated US equities and OPRA. Verify entitlements separately and count any cost once. Prior options cohorts include disputed evidence. Require both W2 review and a new options thesis. |

## Open reconciliation tasks

The VPS operator owns both checks. On Dec 23 retry unresolved items and record a
new date privately if evidence remains missing. The reviewer compares receipts
against the original daily totals privately and records a disposition.

- Dec 17. Confirm the canceled partial purchase and matching sale against final
  broker quantities. A canceled remainder does not erase an execution.
- Dec 18. Identify the unmatched attempt from its terminal broker status.
  Do not infer a rejection from the absence of a completed trade.

Until reconciled, exclude the affected dates from performance and full-day counts.
A later account snapshot cannot establish historical end positions by itself.
