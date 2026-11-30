# B3 | Early-month SPY window

Declared November 30, 2026, before computing B3 outcomes. This is a fixed
early-month test from the turn-of-month catalog entry. The question is whether
the three close-to-close SPY returns after the first trading session of a month
beat a comparably sized window later in that same month.

## Data, signal, and control

- Use yfinance adjusted SPY daily closes from January 1994 through October
  2026 inclusive. Use only complete months, with dates ordered by observed
  trading session. Each expected calendar month must have at least 14 closes.
  A missing month or insufficient close coverage blocks the screen.
- Candidate: long SPY at the close of the first session, exit at the close
  of the fourth session. The session ordinal is observable by decision time.
  The last trading session of the prior month and the close-to-close return
  into the first session are outside this test.
- Primary control: long SPY at the close of the 11th session of the same
  month, exit at the close of the 14th. Both arms hold for three close-to-close
  intervals, use the same fund, and hold cash with zero modeled yield outside
  the specified window. All entry and exit prices are close proxies.
- Charge 5, 10 and 20 bps round trip by subtracting the respective cost from
  each window's gross basis-point return. Report both arms under all three
  cost assumptions, and report drawdown at the end of the modeled windows.

## Decision rule

Primary: paired monthly candidate-minus-control net returns at 10 bps, using
Newey–West lag 3 and a circular 3-month block bootstrap. Require at least 180
paired months, t ≥ 3, a positive candidate net mean at 10 bps, a nonnegative
candidate net mean at 20 bps, positive incremental means in each chronological
half and the last 30%, and no calendar year contributing more than 40% of the
total incremental result. Missing data blocks the result. Failure of any
other gate with complete inputs kills B3. The windows are fixed, with one
primary comparison and no alternate entry or exit search.

A historical survivor needs a separate observation and execution-feasibility
protocol for multi-day equity holdings before a paper decision. This screen
only writes research results.
