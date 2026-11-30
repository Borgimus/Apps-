# A5 | QQQ catch-up relative to SPY

Declared November 30, 2026, before computing A5 outcomes. This is an intraday
long-only relative-value test. The question is whether QQQ outperforms SPY
over the next 30 minutes after an unusually weak QQQ open relative to SPY.

## Data and rule

- Use cached raw Alpaca SIP five-minute SPY and QQQ bars from January 2016
  through November 20, 2026. Apply the existing 60-second historical delay.
  Require the six contiguous five-minute bars from 09:30 through 10:00 ET for
  both symbols. Define each opening return as the 09:55 bar close divided by
  the 09:30 bar open minus one.
- Fit an OLS line with intercept for QQQ opening returns on SPY opening
  returns. Use only the prior 20 available market sessions and require at
  least 15 with both complete opening paths. Use the residual standard error
  with n minus two degrees of freedom. A zero SPY variance or zero residual
  dispersion makes the fit unavailable.
- At the first replay instant when both complete paths are available, by
  10:05 ET, divide QQQ's observed return less its fitted return by the prior
  residual standard error. A residual z-score at or below −1.5 triggers one
  QQQ long for that day. Primary control: buy SPY at the same decision time
  with the same holding period and costs. These separately modeled long
  exposures do not represent a hedged or short portfolio.
- Enter on the next eligible five-minute bar open following the shared
  availability protocol. Price the primary exit at the close of the sixth
  holding bar. Use existing 60-minute, 12:30 and portfolio outputs as
  diagnostics. Count unavailable fits and missing opening inputs separately.
  A missing selected holding bar gives an unresolved outcome.

## Decision rule

Primary: paired daily QQQ-minus-SPY net returns at 10 bps round trip per arm,
with Newey–West lag 6 and the circular six-day block bootstrap. Require five
years of SPY history, at least 100 independent paired candidate days, t ≥ 3,
positive candidate net returns at 10 bps, nonnegative candidate net returns
at 20 bps, positive incremental means in each chronological half and the
final 30%, at most 40% concentration in the largest positive year, and all
selected primary prices resolved. Incomplete coverage blocks the screen.
Failure of any performance gate with complete coverage kills A5. There is one
primary specification and no parameter search.

A historical survivor requires arrival-time replay and forward observation
under the shared protocol. Arrival replay must have enough preceding valid
sessions to estimate the same fit. The historical screen writes research reports.
