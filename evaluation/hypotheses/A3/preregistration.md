# A3 | Opening-gap continuation

Declared November 30, 2026, before computing A3 outcomes. This is a long-only
study of whether a positive opening gap that holds through the first 15
minutes predicts the next 30 minutes. The experiment uses stock-price proxies.

## Inputs and eligibility

- SPY and QQQ, fixed and equally weighted within each observed arm-day. Use
  cached raw Alpaca SIP five-minute bars from January 2016 through November 20,
  2026, with the standard 60-second publication delay. Report each exclusion
  from the eligible sample and preserve missing outcomes as nulls.
- Prior reference: the 15:55–16:00 ET bar close from the immediately previous
  weekday, with Friday as Monday's reference. Require the reference to exist
  for the same symbol. This deliberately excludes the session following a
  weekday market closure or an early close, as well as missing close bars. Do
  not use an older close. Raw prices can reflect distributions or other
  corporate actions. Any resulting limitations are reported with the evidence.
- Require all three contiguous five-minute bars starting at 09:30, 09:35 and
  09:40 ET. Decide at the latest of their availability times, by 09:50 ET. Each
  of the three closes must be at or above the 09:30 bar's open. Price thresholds
  are inclusive except for the control's outer boundaries.

## Signal and control

Define the gap as 10,000 × (09:30 open / prior close − 1). Go long when the
gap is at least +50 bps and the opening hold condition is met. The primary
control is a long on the same instruments and decision clock, with the same
hold condition, when the absolute gap is strictly below 10 bps. The gap band
between arms, adverse gaps outside the control, and openings that fail the hold
condition are excluded. Take at most one outcome per symbol, session, and arm.

Use the first five-minute bar open at or after the decision and price the
primary exit at the close of the sixth consecutive holding bar. Use the
existing 60-minute and 12:30 exits and standalone/shared-slot replays as
diagnostics only. Missing required holding bars leave a null outcome.

## Decision rule

Use the existing unpaired, day-clustered protocol. Compare the mean of daily
returns for A3 with the mean for its near-flat-gap control, both net of 10 bps
round trip. Report the bootstrap interval, the t-statistic, split and yearly
results, 5/10/20 bps costs, and independent days per arm.

Require five years of SPY history, at least 100 independent candidate days,
a t-statistic of at least 3, positive candidate mean at 10 bps, nonnegative
candidate mean at 20 bps, positive incremental means in both chronological
halves and the final 30%, and at most 40% concentration in the largest positive
year. Any unresolved primary outcome blocks the screen. With resolved
outcomes and sufficient historical coverage, failure of any gate kills A3.
There is one primary specification and no sensitivity grid or alternate rule.

A historical survivor needs arrival-time replay and a forward test under the
shared protocol before any paper decision. Current morning archives need a
same-feed prior-close reference before an A3 arrival-time replay is possible.
