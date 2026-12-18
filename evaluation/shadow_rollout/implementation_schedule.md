# W2 through W21 implementation schedule

**Planning baseline • December 18, 2026 • Eastern time • No activation authorized**

Start with the [data handoff](data_handoff.md) and its [blank session manifest](session_manifest.template.json).
Before the foundation stage, read the [schedule review](schedule_review.md) and record
the owner's decision on each item.
Use the four stages below to answer two questions first. Can the system identify
short opportunities independently of its long filter? Can a simulated $2,000
account sustain the approach after costs and restrictions?

## Milestones and decisions

Dates are earliest targets assuming the preceding evidence is accepted. The
implementer builds and tests. The operator validates the VPS. The owner reviews
each transition. A reminder requests review only. An incomplete milestone moves
the dependent work to the next available full session after sign-off.

| Stage and target | Work and evidence due | Review date | Core books after activation |
|---|---|---|---:|
| Handoff · Dec 18–23, 2026 | Map sources, build read-only export, restore two session bundles, distinguish execution evidence from unavailable replay data | Dec 23 | 1 |
| Foundation · Dec 28–31 | Build shared capture, isolated simulation, private storage, comparison report and Phase 1 rules. Rehearse failure and rollback with synthetic data. | Dec 31 | 1 |
| 1 · Jan 4–8, 2027 | Add W11–W16. Observe five qualifying sessions. Compare directions and fractional versus whole-share access. Prepare Phase 2 offline. | Jan 8 | 7 |
| 2 · Jan 11–15 | Add W17–W19. Observe five qualifying sessions. Verify simulated capital restrictions and adverse moves. Prepare Phase 3 offline. | Jan 15 | 10 |
| 3 · Jan 19–Feb 1 | Add W3–W10. Observe ten qualifying sessions. Compare one rule change at a time. Test options plumbing with fixtures and check entitlements. | Feb 1 | 18 |
| 4 · Feb 2–Mar 2 | Add W20–W21 only after the data gate. Target 20 matched, full sessions for the options pilot and paired feed comparison. | Mar 2 | 20 |

The core count includes the existing W2 paper book. W2-IEX and W2-SIP are
additional diagnostic controls. Budget for **22 records at peak** across one
paper book, 19 strategy shadows and two diagnostic shadows. No additional
broker orders. W2-IEX can begin with the foundation. W2-SIP starts only with
verified real-time SIP access. If SIP is available before OPRA the feed study
can proceed independently on equities. Count its 20 matched sessions separately.

The [NYSE calendar](https://www.nyse.com/trade/hours-calendars) excludes Dec 25,
Jan 1, Jan 18 and Feb 15 from these windows. Dec 24 is a shortened session.
Keep it for operational checks only. Recheck the broker calendar for exceptions.
If both reported Dec 17–18 runs qualify, W2 can reach its own 20th full session
on Jan 19. Missing, early-close and partial days never accelerate a review.
A complete day with no qualifying trade still counts for operational coverage.

## Work sequence and acceptance

### Handoff and foundation

- **Dec 18–21 • Implementation.** Inventory the pinned builds and freeze the
  W2 reference. Prepare a private staging directory and an offline exporter with
  synthetic fixtures for zero fills, partial executions, retries and stale data.
- **Dec 22–23 • Operations.** Restore the Dec 17 and Dec 18 execution bundles
  into a clean store. Require cent-level reconciliation, explicit broker check,
  no duplicate rows on re-import and a recorded disposition for every gap.
  Keep unsupported historical signal replays excluded.
- **Dec 28–29 • Implementation.** Design one shared scan per feed, pre-filter
  long and short capture, one worker and independent ledgers. Add market,
  sector and SPY/QQQ controls. Record usable observations and missed ones.
  Build W2-IEX from the pinned W2 rules using the same simulator as the shadows.
- **Dec 30–31 • Verification.** Freeze the first six shadow rules. Replay a
  full synthetic session and twice its peak event rate with all 22 ledger
  slots allocated. Drill a restart during a split exit, delayed data, HTTP 403
  and 429, disk pressure and a failed worker. Review W2 service timing against
  the baseline. If the build needs more time, delay Phase 1.

### Strategy register

These are design hypotheses. Before the first run, commit each exact rule,
eligibility filters, inputs, thresholds, version, costs, comparison, exclusions,
and pass or retirement criteria. Register changes under new versions. An
unavailable input blocks the affected test and stays visible on the board.

| Book | Question or rule | Primary comparison |
|---|---|---|
| W2 | Existing IEX whole-share, long-only paper execution, 10 slots, 30 daily attempts, $1,000 per buy, $30 realized loss gate | W2-IEX for execution differences |
| W11 | Mirrored negative momentum, red minute, shortable and easy to borrow, whole shares | W2-IEX on the same dates, also versus a common eligible universe |
| W12 | Five long and five short slots, unused capacity stays cash | W11 and W2-IEX |
| W13 | Set long and short slots from observed market trend and breadth, including a cash regime | W12 |
| W14 | Rank strength and weakness against mapped sectors | W12, same symbols and sector coverage |
| W15 | $2,000, fractional longs where eligible, no borrowing | W16 |
| W16 | $2,000, whole-share longs, no borrowing | W15, record price exclusions |
| W17 | $2,000, up to 2x simulated intraday exposure | W16 |
| W18 | $2,000, up to 4x simulated intraday exposure | W17 and W16 |
| W19 | $2,000, both directions, whole shares, borrow checks | W16 and a risk-matched W12 |
| W3 | Add VWAP confirmation | W2-IEX |
| W4 | Confirm momentum with sector strength | W2-IEX |
| W5 | Trail gains using executable quotes | W2-IEX with matched entries |
| W6 | Change holding time using information available before exit | W2-IEX with matched entries |
| W7 | Filter entries by broader market direction | W2-IEX |
| W8 | Require accelerating volume versus a prior same-clock baseline | W2-IEX |
| W9 | Exit long positions on exhaustion or reversal | W2-IEX with matched entries |
| W10 | Restrict correlated holdings and duplicate issuer exposure | W2-IEX |
| W20 | $2,000, whole long calls and puts with bounded premiums and explicit expiration rules | W19 plus cash benchmark |
| W21 | $2,000, one shared allocation across equities and long options | W19 and W20 |

For matched exit comparisons, report both signal-level outcomes and feasible
portfolios. A longer hold consumes a slot. Never assume the same later trade
could be opened in a full book. Each shadow has its own running balance, cash,
restricted funds, marks, order history and position limits.

### Proposed simulation rules

- Leave W2 as deployed. Its $10,000 maximum combined entry cost is a sizing
  ceiling. Obtain actual starting equity before reporting an account return.
  Use a separate $10,000 modeled starting balance for W2-IEX, W2-SIP, W3–W14.
- Start each W15–W21 book independently at $2,000 and carry its equity across
  sessions. For W15/W16 propose $200 per slot and a $6 realized loss gate,
  proportional to W2. Keep the same loss gate for W17–W21 for comparison.
  Freeze dollar caps and protective exits before results. Buying power is a
  ceiling. A loss gate only stops new entries.
- Read the applicable instrument and account restrictions at decision time.
  Reject missing eligibility, insufficient buying power or unavailable borrow.
  Model maintenance and intraday equity checks, lost leverage eligibility below
  the applicable threshold, fees and short-cover risk. Include an unleveraged
  cash comparator with settlement constraints. No fractional shorts.
- Prefer the first eligible quote after modeled latency. Use ask to buy or
  cover, bid to sell or short, with limit, size, partial-fill and cancellation
  rules. Record spread, slippage and fees once. Missing quotes remain unresolved.
  Count unpaid, requested or failed observations separately from fills.

## Release gates

These are proposed operating targets for the 1 vCPU, 1 GB VPS. Measure them
before activation. They are separate from any investment decision.

| Review | Evidence needed to proceed |
|---|---|
| Every transition | Dated data receipt and release hashes. No lost or duplicate fills, unowned orders, shadow access to broker credentials, unexplained P&L differences, or W2 exits delayed by the research worker. Demonstrated independent shutdown and restore. |
| Foundation to 1 | Accepted private handoff and replay, tested Phase 1 rules, pre-filter observations including declining names, clean 22-book stress run and no changes to W2 decisions on the same replay. |
| 1 to 2 | Five full qualifying sessions. Reconcile long, short and fractional journals. Test a partial cover and unavailable borrow. Show rejected signals by reason and usable direction coverage. |
| 2 to 3 | Five additional full qualifying sessions. Verify $2,000 ledgers, the below-threshold case, restricted instruments, margin deficits and no use of future data. |
| 3 to 4 | Ten additional full qualifying sessions. Verify both real-time SIP and OPRA separately with the intended keys and permissions. Validate stock and option quote age, sizes, Greeks, spreads, whole contracts, expiration handling and premium limits. Require separate owner approval for any purchase. |
| Final review | At least 20 matched full sessions for each comparison being reported. Include fees, fill sensitivity, exposure, drawdown and missing coverage. Keep collecting if directions or market conditions are underrepresented. No automatic promotion. |

Proposed resource limits for the first rehearsal are **128 MiB** maximum
shadow-worker RAM, **20% of one CPU** and **2 GiB** disk reserve. Start with a
bounded queue. Pause shadows if available memory falls below 200 MiB, disk
reserve is breached, data backs up past its validity window, or W2 health
deteriorates. Track scan duration, submit and exit lag, API utilization,
peak RAM, archive growth and restart counts. Require no OOM events or W2
throttling attributable to shadows and at most 10% additional p95 scan time
on matched replays. If headroom is inadequate, move additional books to
post-session replay or reduce the active batch. Do not expand the VPS by default.

A qualifying session needs a full exchange day, complete status reporting,
a valid observation log for all decisions under review, explainable skips,
no unresolved positions, and matching end balances. A failed or incomplete
session remains logged with its reason and does not count toward that gate.
One source outage should not invalidate unrelated books.

## Feed test and reporting

- W2 remains on IEX. Keep W2-IEX and W2-SIP identical in simulator version,
  starting equity, clock, universe, sizing and fill assumptions. Vary only the
  input feed. Report differences in eligibility, turnover rank, price and fill
  coverage. Compare matching dates, including days when only one generates trades.
- OPRA supplies option observations for W20 and W21. V1's earlier 403 does
  not identify which endpoint failed. Check calendar, SIP and OPRA separately.
  On denial, hold affected books and report data gaps. Never silently substitute
  indicative quotes. Verify plan, agreement, cost and renewal date before any
  paid trial. Charge the actual subscription once for the combined operation.
  Also show its standalone burden for a $2,000 account. A 20-session window may
  cross a billing date. No automatic renewal assumption or spending authorization.
- The operator publishes one private daily comparison after reconciliation.
  Keep W2 ntfy close alerts intact. Use one proposed shadow digest with
  coverage, counts, P&L after costs, return on equity, drawdown, gross and net
  exposure, margin breaches and incidents. The board must distinguish paper
  fills, simulation, unresolved outcomes and disabled books.
- Compare daily results with same-window SPY and QQQ and the named control.
  Report up, down and sideways sessions using rules frozen in advance.
  Treat correlated trades on a day as dependent. Record all versions and
  comparisons, preserve a later untouched validation period and account for
  multiple testing. A good leaderboard rank alone cannot qualify a strategy.

Record review outcomes in the [decision log](phase_reviews.csv). Use READY,
HOLD or BLOCKED with a dated evidence reference, reviewer and next action.
Keep private references opaque. If evidence is unavailable, report HOLD.
Never let a calendar entry authorize an order, installation or purchase.

## References

- [W2 definition](../stock_paper_w2.md) and [W1 scanner and selection rules](../stock_paper_cohort.md)
- [Alpaca data plans](https://docs.alpaca.markets/us/docs/about-market-data-api) and [market data FAQ](https://docs.alpaca.markets/us/docs/market-data-faq)
- [Alpaca fractional orders](https://docs.alpaca.markets/us/docs/fractional-trading), [margin](https://docs.alpaca.markets/us/docs/margin-and-short-selling) and [paper trading limitations](https://docs.alpaca.markets/us/docs/paper-trading)
