# A4 | Recurring time-of-day demand

Fixed first test of the time-of-day mechanism on QQQ, with SPY as the
calendar. Recurring institutional schedules could concentrate buying at the
same time. At the first publication of today's QQQ 09:55 bar before 10:05
Eastern, use only the preceding 20 sessions. Require the six bars from 10:05
through 10:30 inclusive on each prior date. If at least 14 of the 20
open-to-final-close returns were positive, buy QQQ. Compare with QQQ at the
same time when 9 to 11 were positive. Other counts and incomplete inputs
are ineligible. This checks persistence on one ETF, with no extrapolation
to the broad universe. No tuning or alternate clocks.

Protocol 1, SIP only, 2016-01-01 through 2026-11-20, bar close plus 60 seconds,
next bar open, primary 30 minutes. Use unpaired daily means after 10 bps,
Newey-West lag 6 and all eight historical gates in ../protocol.md.
Missing primary outcomes block. A failed gate otherwise kills. No orders.
