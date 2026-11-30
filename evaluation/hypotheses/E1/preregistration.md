# E1 | Multi-asset trend

Declared November 30, 2026, before computing E1 outcomes. The test asks whether
holding four diversified asset sleeves only while their own 12-month trend is
positive beats always holding the same sleeves. It is a historical research
proxy for a monthly strategy.

## Data and timing

- Fixed sleeves: SPY (US equities), IEF (US Treasury bonds), GLD (gold), and
  DBC (commodities). Use yfinance adjusted daily closes from January 1, 2007
  through November 20, 2026. The fixed surviving funds limit generalization.
- Use the SPY calendar to identify each month's last available session and
  the first session of each following month. Use identical required dates
  for all four instruments. Missing months or required prices block the
  result and are listed in the report.
- Compare the last session's close of the formation month with the last
  session's close 12 calendar months earlier. Strictly positive change gives
  a 25% target weight for that sleeve, otherwise hold that sleeve in cash.
  Cash earns zero in this model. Eligible sleeves do not absorb cash from
  other sleeves. The primary control rebalances to 25% in every sleeve.
- Both arms rebalance at the first session's close of the next month and
  mark the period at the same close one month later. The final included
  holding month is October 2026. A formation month's rebalance price is not
  an input to the signal. Start both arms in cash and mark the ending value
  without imposing a final liquidation.

## Costs and promotion

Charge 5, 10 and 20 bps per traded dollar of buy or sell ETF turnover. For
each ETF, turnover is absolute target weight minus the weight carried from the
last period after return drift. Multiply gross portfolio growth by one minus
the cost times turnover. Within-period weights use gross asset returns. Cash
movements have zero transaction cost. Report mean net monthly returns, turnover
and month-end drawdown for both arms in all three scenarios.

Primary: paired monthly candidate-minus-control net returns at 10 bps. Use
Newey–West lag 3 and the circular 3-month block bootstrap. Require at least 180
complete paired months, t ≥ 3, positive candidate net mean at 10 bps, nonnegative
candidate net mean at 20 bps, positive incremental means in each chronological
half and the final 30%, and at most 40% of total incremental return attributable
to any single year. Any missing required price blocks the result. Failure of
any performance gate with complete inputs kills the rule. Drawdown and cost
sensitivities are diagnostics. This is the only rule and primary control.

A historical survivor requires a separate monthly forward protocol and review
before any execution work. The VPS observer and operational portfolio remain
outside this study.
