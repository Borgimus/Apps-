# B2 | Overnight ahead of scheduled FOMC decisions

Declared November 30, 2026, before joining the Federal Reserve calendar to SPY
prices. This fixed-window test measures only the overnight interval ending at
the regular-session open on a scheduled FOMC decision date. It tests whether
that interval outperforms matched ordinary overnights.

## Inputs and sample

- Use yfinance adjusted SPY opens and closes from January 2010 through
  December 2025, as in B1. The ordered dates define the observed US equity
  sessions. Use prices as research proxies for splits and distributions.
- The committed `fomc_dates.csv` records final dates of regularly scheduled
  FOMC meetings in the Board's historical archive for 2010–2020 and its public
  meeting calendar for 2021–2025. Exclude notation votes, conference calls,
  unscheduled meetings and the canceled March 2020 meeting. The calendar is
  fixed before pricing the experiment. Its SHA-256 is
  `e65cd4deb0b1ead7f87b1cee6061a0f520ffc781fa3042452e10e8cfc2d0428f`.
- Candidate: long SPY from the preceding observed session close to the open
  on that meeting's final date. The primary control enters and exits at the
  identical relative clock on an ordinary session. Search first exactly seven
  calendar days before the event and then exactly 14 days before. A control
  must have a preceding session, the same number of calendar days since its
  preceding close as the candidate, a date outside the event list, and no
  prior reuse as a control. Choose the first eligible date in that fixed order.
- A missing required event price blocks the screen. List dates with no eligible
  control separately, exclude those pairs, and keep the 100-pair minimum.
  Charge each arm 5, 10 and 20 bps per round trip. Idle cash earns zero.

## Decision rule

Primary: paired event-minus-control returns at 10 bps, keyed by event date.
Use Newey–West lag 6 and a circular six-observation block bootstrap. Require
five years of price history, 100 matched events, t ≥ 3, positive mean candidate
net returns at 10 bps, nonnegative at 20 bps, positive effect in both halves
and the final 30%, no year accounting for more than 40% of the positive net
incremental total, and complete event outcomes. Any failed performance gate
with complete prices kills this fixed rule. There is no alternate window.

A historical survivor requires prospective observation and feasibility review
of the overnight equity order path before any paper execution decision.
