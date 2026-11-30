# B1 | SPY overnight drift

Declared November 30, 2026, before computing B1 outcomes. This test compares
SPY's overnight and regular-session returns with identical per-trade costs.

## Data and trade windows

- Use yfinance split- and distribution-adjusted SPY opens and closes from
  January 1994 through October 2026 inclusive. The trading calendar is the
  source's ordered regular-session rows. Report date coverage and the number
  of rows. Each expected month must have at least 14 valid daily rows.
- For each observed session after the first, go long SPY at the preceding
  session's closing price and exit at the current session's opening price.
  The primary control goes long at the current session's opening price and
  exits at its closing price. Pair results by the current session date.
- Both arms use fixed timing, with one full-notional round trip per paired
  day. The overnight window includes weekends and holidays. Use no cash
  yield for idle periods. Treat adjusted prices as research proxies for
  comparable returns across distributions and splits.
- Subtract 5, 10 and 20 bps round trip from each arm's gross return. Report
  each arm's mean and the maximum drawdown measured after each completed
  window. Missing required prices or insufficient monthly coverage block the
  experiment. There is one primary comparison and no window search.

## Decision rule

Primary: paired overnight-minus-daytime daily net returns at 10 bps, using
Newey–West lag 6 and a circular six-day block bootstrap. Require at least five
years of coverage and 100 paired days, t ≥ 3, a positive overnight mean at
10 bps, a nonnegative overnight mean at 20 bps, positive incremental means in
both chronological halves and the last 30%, and at most 40% of the positive
incremental total attributable to any one year. A failure with complete
inputs kills the rule. The alternate costs and drawdowns are diagnostics.

A historical survivor needs prospective observation and a separate feasibility
review for close and open executions and overnight exposure before any paper
trading decision. This daily-data screen writes research reports.
