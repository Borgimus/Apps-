# W2 through W21 implementation schedule

**Revised December 18, 2026 · Eastern time · Research and paper only**

Start with the [handoff](data_handoff.md), [review](schedule_review.md) and
[owner decisions](review_decisions.md). Record evidence in the [decision log](phase_reviews.csv).
Only the existing W2 runner may send paper orders. New books run offline on
captured observations. No service, account, purchase or strategy activation
is authorized by a date or by completing this document.

## Operational checkpoints

| Earliest window | Work | Review |
|---|---|---|
| Dec 18–23, 2026 | Restore both W2 journals, verify against private broker history and repeat import. | Dec 23 |
| Dec 28–Jan 8, 2027 | Check VPS headroom, capture before filtering, build isolated replay and W2-IEX control, preregister and screen historical proxies. | Jan 8 |
| Jan 11–15 | Five qualifying sessions of feasibility work. W11 borrow observations, W15–W19 capital constraints, W2-IEX. | Jan 15 |
| Jan 19–22 | Independent W2 review after 20 qualifying full days. Allow time for data repair or hold. | Jan 19 alert, Jan 22 decision target |
| Jan 25–Feb 5 | Ten additional qualifying sessions for approved survivors and forward-only questions, including W12–W14 where justified. | Feb 5 |
| Feb 8–Mar 8 | Conditional W20 and W21 pilot. Require 20 matched full sessions for each options or feed comparison. | Mar 8 |
| From Mar 9 | Extended validation, staggered by registered endpoint. | Evidence driven |

The [NYSE calendar](https://www.nyse.com/trade/hours-calendars) excludes Dec 25,
Jan 1, Jan 18 and Feb 15. Use Dec 24 only for operational checks. Verify the
broker calendar. Jan 19 is W2's earliest 20th full session if both baseline days
and every subsequent full session qualify. Check W2 independently even if
infrastructure slips. The owner must accept both tracks before expansion.
A missed gate defers dependent work to the next full session after sign-off.

## Work sequence

1. Reconcile W2 without changing it. Distinguish available execution evidence
   from missing quote paths. Follow the [receipt review](review_decisions.md#w2-h1).
2. During market hours collect both directions before filtering. Record arrival
   times, effective eligibility, quotes, sizes, benchmark and exit paths. Keep
   one bounded stream per feed. Verify clocks, logging, resource limits and
   credential isolation. No new broad scan competes with W2.
3. After 12:15 ET, once W2 is reconciled flat and the capture is sealed, run a
   single credential-free worker. Avoid the research queue or use another
   authorized host. Replay strictly in observation order with latency, never
   using future observations. Pause on missing inputs. Prove deterministic
   restart after a split exit and rehearse delays, HTTP 403/429 and disk pressure.
4. Freeze the control and each test before viewing outcomes. Screen W3, W4,
   W6–W8, W10, W11 and W14 offline where inputs allow. The existing
   [protocol](../hypotheses/protocol.md) uses five-minute bars and a fixed
   panel. Label approximations explicitly. Require a new short-aware protocol,
   timestamped membership and sector mappings for relevant tests. A proxy
   cannot verify W2 minute quotes, broad turnover rank, fills or borrow.
   Missing coverage blocks a conclusion. W5 and W9 need executable exit paths.
5. Carry only approved survivors and questions requiring new data into forward
   work. Feasibility observations cannot double as validation. Retain 22 as
   the synthetic stress ceiling including two controls. No default 22-book
   activation. W2-SIP may start separately on verified access.

## Strategy register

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

## Proposed simulation rules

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
  cash comparator that tracks settled cash and settlement dates separately
  from 1x margin. No fractional shorts. Below $2,000 disable new leverage
  and shorts. At or above it allow only the lesser of account permissions,
  instrument limits, dynamic buying power, modeled risk and the book ceiling.
  Verify actual paper and live rules separately. Charge modeled borrow costs.
  Test threshold crossings, pending orders and forced reductions. Report
  attempts blocked by each reason and idle capacity. No fixed 4x assumption.
- Prefer the first eligible quote after modeled latency. Use ask to buy or
  cover, bid to sell or short, with limit, size, partial-fill and cancellation
  rules. Record spread, slippage and fees once. Missing quotes remain unresolved.
  Count unpaid, requested or failed observations separately from fills.

## Operational acceptance

Require dated receipts, source hashes, independent shutdown and restore,
zero unexplained differences, duplicates, unowned orders or delayed W2 exits.
During foundation, test twice the peak capture rate with simultaneous exits
and a separate 22-ledger offline replay. Require identical W2 decisions on
matched inputs. Rehearse unavailable borrow, partial covers, fractional
rejections and capital restrictions before feasibility sign-off. Before
options require separate real-time SIP and OPRA checks, quote age, size,
Greeks, whole contracts, spreads, expiration and premium tests. A failed
feed cannot delay an independent eligible equity test.

Proposed resource limits for the first rehearsal are **128 MiB** maximum
shadow-worker RAM, **20% of one CPU** and **2 GiB** disk reserve. Start with a
bounded queue. Pause shadows if available memory falls below 200 MiB, disk
reserve is breached, data backs up past its validity window, or W2 health
deteriorates. Track scan duration, submit and exit lag, API utilization,
peak RAM, archive growth and restart counts. Require no OOM events or W2
throttling attributable to shadows and at most 10% additional p95 scan time
on matched replays. Keep the existing 1 GB VPS. No resize is scheduled or
required for the rollout. Reduce batches or move replay off-host if necessary.
Keep additional capture disabled if the host cannot protect W2.

Before reconsidering capacity, correlate kernel memory events or sustained
host memory pressure with service peaks, restarts and W2 timing. Check the
affected unit's MemoryMax and memory events. A service reaching its own
limit can fail even with available host RAM. Record the evidence and review
the cause with the owner before proposing a paid change.

A qualifying session needs a full exchange day, complete status reporting,
a valid observation log for all decisions under review, explainable skips,
no unresolved positions, and matching end balances. A failed or incomplete
session remains logged with its reason and does not count toward that gate.
One source outage should not invalidate unrelated books.

## Performance evidence

Use the existing stage-one historical gates including at least five years,
100 candidate days, t ≥ 3, temporal stability and cost stress. Separately
register one primary comparison per strategy and the full family before
testing. Use Holm correction at familywise 5% across all registered primary
comparisons. Retain untested family members as p=1. No optional stopping.

Before validation, estimate variability of paired daily net returns on a
disjoint calibration sample, accounting for serial dependence. Freeze a
minimum worthwhile net effect in basis points, 80% power target and the
required sample from a block-resampling power study at conservative 0.05
divided by family size. Record inputs, seed, endpoint and exclusion rules.
Two days of W2 cannot calibrate this. Require the larger of the registered
sample and 60 new valid sessions, plus at least 100 eligible signals. Mark
insufficient samples inconclusive. The March review is operational only.

## Feed test and reporting

- Every execution report compares two simulations. Alpaca paper uses its
  own fill model. The shadow estimates fills from observed IEX quotes.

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
