# A6 | Cross-sector breadth

A broad advance may persist longer than a narrow one. Measure SPY, XLF,
XLK, XLY and SMH from 09:30 open to the close of the 09:55 bar Eastern.
Require both endpoints on all five instruments. At the last endpoint's
publication before 10:05 require positive SPY. Buy SPY if all four proxies
are up. The control buys SPY if exactly two are up. All other days are
ineligible. SMH and XLK overlap, so the counts are a fixed descriptive
signal and do not represent independent samples.

Protocol 1, SIP only, 2016-01-01 through 2026-11-20, bar close plus 60 seconds,
next bar open, primary 30 minutes. Compare unpaired net daily means at
10 bps, Newey-West lag 6 and all eight historical gates in ../protocol.md.
Missing primary outcomes block. A failed gate otherwise kills. No orders.
