# Review of the W2–W21 shadow rollout schedule

**December 18, 2026 • Review of [implementation_schedule.md](implementation_schedule.md)
and [data_handoff.md](data_handoff.md) at `0dc5bf4` • Advisory, no activation authorized**

Read this before starting the foundation stage. It does not change the data
handoff. The export, digests, idempotent re-import, privacy rules and isolation
from W2 are sound and should proceed as written through December 23.

The concerns are about what follows. The schedule:

- adds 19 strategy variants faster than evidence can support them;
- includes $2,000-account books that broker rules may make unreachable;
- loads more work onto the 1 GB VPS that froze on November 22, 2026.

Items are ordered by priority. Each ends with the change it asks for.

---

## 1. Review W2 before building on it

**Finding.** W2 began on December 17 and had two sessions when the schedule was
written.

- W3–W10 are modifications of W2's rule. W11–W14 mirror it on the short side.
- The strategy research program has screened 15 hypotheses and found no
  tradeable edge (`evaluation/hypotheses/registry.json` on
  `agent/strategy-research-b1`).
- The nearest relative of W2's entry rule, A3 opening-gap continuation, was
  killed at −0.43 bps against its control.
- Phase 3 adds W3–W10 on **January 19, 2027**. That is the same day W2
  reaches its own 20th full session, its first review point, if December 17
  and 18 qualify.

**Change.**
- Hold W2's 20-session review before activating W3–W10.
- Decide at that review whether the W2 family justifies eight refinements.
- Add a written rule for what happens to W3–W14 if W2's base rule fails its
  review.

## 2. Separate operational gates from performance evidence

**Finding.** The gates require 5, 5, 10 and 20 matched sessions. That is
adequate for operational checks: no lost or duplicate fills, reconciliation,
isolation and restore. It cannot establish performance.

- The program's own screening bar was at least 100 independent days and a
  t-statistic of 3.
- The effects found so far were a few basis points.
- Twenty sessions of 22 books, all trading overlapping names on the same
  days, will produce a ranking driven mostly by chance.

**Change.**
- Label the stage gates as operational only.
- For each strategy, pre-register a performance sample size derived from the
  smallest effect worth acting on, and the variance measured in W2's first
  sessions.
- Name the multiple-testing method in advance. "Account for multiple testing"
  is not a method; use, for example, a Holm or Benjamini–Hochberg correction
  across all registered comparisons, or a t ≥ 3 threshold.
- At the March 2 review, report each book as operationally verified, with
  performance as "insufficient sample" unless it meets its own registered
  size.

## 3. Screen the history-testable variants offline first

**Finding.** Several books need only minute bars and can be tested on years of
history with the existing replay tool (PRs #34–#37):

| Book | Variant |
| --- | --- |
| W3 | VWAP confirmation |
| W4 | Sector confirmation |
| W6 | Holding time |
| W7 | Market direction |
| W8 | Volume acceleration |
| W10 | Correlation limits |
| W11, W14 | Direction and sector ranking, ignoring borrow eligibility |

Only some questions need forward capture:

- borrow and easy-to-borrow status (W11, W19);
- fractional orders and settlement (W15);
- margin and buying-power limits (W17–W19);
- options (W20, W21);
- the feed comparison (W2-IEX, W2-SIP).

**Change.**
- During the foundation stage, register and screen the history-testable
  variants offline, under the program's existing stage-1 criteria.
- Run forward shadows only for the questions above, and for any historical
  survivors.
- This reduces the live book count from 22 to roughly 6–8, and answers most
  rule questions in days instead of by March.

## 4. Model day-trade and settlement limits in the $2,000 books

**Finding.** W2's pattern is up to 30 entries per session, each held for 30
minutes. As we understand FINRA's pattern day trader rule, a margin account
with less than $25,000 is limited to three day trades in any five business
days. The higher intraday buying power needed for 4× exposure also requires
pattern day trader status.

- **W18:** 4× intraday exposure is likely unreachable at $2,000.
- **W17 and W19:** heavily constrained.
- **W15 and W16 as cash accounts:** they avoid the rule, but can reuse
  proceeds only after settlement, so they will trade rarely.
- **W20 and W21:** long options held intraday also count as day trades.

The schedule refers to "lost leverage eligibility below the applicable
threshold" and a settlement-constrained cash comparator, but does not name
these limits. FINRA has proposed changes to the pattern day trader rule.
Verify the rule in force, and Alpaca's paper and live enforcement, before
freezing simulator rules.

**Change.**
- Implement day-trade counting, the equity threshold and settlement
  constraints explicitly in the W15–W21 simulator, with tests.
- Report blocked entries by reason.
- Decide in advance how to read a book that is mostly idle because of these
  limits. That alone may answer "can a $2,000 account sustain the approach".

## 5. Protect the VPS: simulate after the session, and resize

**Finding.** The 1 vCPU / 1 GB droplet became unresponsive on November 22,
2026.

- It had 123 days of uptime and a cron restart storm.
- Strategy research jobs ran on it the same day.
- It needed a power cycle, and the cause was never confirmed.

The schedule would add live long-and-short candidate capture with quotes, and
a 22-book simulation worker, to a host already running:

- W1/W2 paper execution;
- full-roster scans;
- the legacy observer;
- the dashboard.

It also says "Do not expand the VPS by default."

**Change.**
- **Make post-session replay the default for every shadow book.** Shadows
  place no orders, so simulating them live adds risk without adding
  information, and replaying captured data is reproducible. Only capture must
  run during the session. Run the simulator after 12:15 ET, or on another
  machine.
- **Resize the droplet to at least 2 GB**, or add swap, before the foundation
  stage. The cost is small against losing W2 sessions to memory exhaustion.
  Record peak memory before and after.
- **Enable persistent journald logging.** Then a future freeze leaves evidence
  (`mkdir -p /var/log/journal`).
- **Add a clock-synchronization check** (`timedatectl` or chrony status) to
  preflight. Arrival and exchange timestamps are central to this design, and
  clock drift corrupts them silently.

## 6. Give the collector its own API keys

**Finding.** If capture uses W2's API keys, its data requests may share W2's
request budget. A burst of capture requests could then return 429 errors
while W2 is submitting exits. The drills cover 429 handling, but not
contention during a W2 exit burst.

**Change.**
- Use separate data-only keys for capture, ideally from a separate, flat
  paper account. This also enforces the rule that shadows never hold W2's
  broker credentials.
- Reserve request headroom for W2.
- Add a drill: a capture burst during simultaneous W2 exits must not raise W2's
  exit lag.

## 7. Add slack to the calendar

The holiday dates check out:

- December 24 is an early close.
- December 25, January 1, January 18 and February 15 are closed.
- Phase 3 has exactly 10 sessions; Phase 4 has 21.

But there is no slack:

- **Foundation (December 28–31).** Four holiday-week days to build shared
  capture, the simulator, storage, reports and Phase 1 rules, plus every
  failure drill. Expect it to slip, and plan for it.
- **Phase 1** reviews on January 8, the day of its fifth session. One outage
  moves the review, and this project has lost sessions to outages several
  times.
- **Phases 2 and 3** depend on code "prepared offline" during the previous
  phase, so builds and reviews overlap.

**Change.**
- Add a one-week buffer before Phase 3, and hold W2's review in it (item 1).
- Treat the slip rule as the expected path.

## 8. Smaller points

- **Neither side of the execution comparison is a real fill.** W2's Alpaca
  paper fills are themselves simulated, and shadow fills use IEX quotes, which
  are not the consolidated best price. "W2 versus W2-IEX" compares two
  models. Say so in every report.
- **Check whether one Alpaca plan covers both real-time SIP and OPRA** before
  planning separate trials. That changes the cost and the order of the W2-SIP
  and W20–W21 work.
- **Give the December 17–18 discrepancies an owner and a retry date by
  December 23.** These are the partially filled cancelled purchase and the
  extra entry attempt. Until resolved, those sessions stay out of
  comparisons, as the handoff already says.
- **W20 and W21 revisit long intraday options,** where the original options
  experiment lost about $1,258 over 106 fills (P1 in the registry). Keep them
  behind item 1's review as well as the data gate.

## Suggested revised sequence

| Window | Work |
| --- | --- |
| Dec 18–23 | Data handoff as written: export, restore, reconcile December 17–18 |
| Dec 28 – early Jan | Resize or add swap. Build capture with post-session simulation. Register and screen W3, W4, W6–W8, W10, W11 and W14 on history |
| January | Forward shadows only for borrow, fractional, settlement, day-trade limits and W2-IEX, plus any historical survivors |
| Buffer week, around Jan 19 | W2's 20-session review. Decide whether the W2 family justifies more variants |
| After the review | Remaining forward books. Options only after the data and plan decision, with day-trade limits modelled |

Record the owner's decision on each item in [phase_reviews.csv](phase_reviews.csv)
or a linked note before the foundation stage starts.
