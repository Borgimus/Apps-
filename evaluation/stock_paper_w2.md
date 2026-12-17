# W2 | Concurrent paper positions

This version follows W1 with a new ledger and order ID prefix. It keeps
the W1 market, feed, selection rule, fees treatment, directions, holding
period and cutoff times. Compare execution separately from W1. No live
account or options path is enabled.

Allow at most 10 concurrent symbols and 30 entry attempts per Eastern
session. Buy once per symbol, with a fresh paper cash and buying power
check between submissions. A working or partly filled buy reserves one
slot. Rejected, expired and canceled buys consume an attempt. Cap each
buy at $1,000, up to $10,000 in combined entry cost. Market values can
move beyond that. At $30 cumulative net realized loss block new entries,
while still servicing exits. This does not cap losses.

Reconcile each broker order by client ID, match each confirmed holding
to the broker's long quantity, and close independently after 30 minutes
from entry submission or at 12:15 ET. Never duplicate a pending exit.
All due sells are processed before new entries. A stop requests cancellation
of open buys and closeout of owned positions. Keep execution running and
check Alpaca until flat. Outages, unexpected exposure, halts and broker
errors can delay exits. A paper fill is not proof of live execution quality.

Use scripts/ops/upgrade_w2.sh on the pinned W1 installation outside
09:00-16:00 Eastern while flat, with no W1 orders today. The upgrade
checks both versions and backs up the previous service definitions,
release pointer, marker and ledger. It leaves the scanner schedule, research
queue, original observer and W1 journal intact. W2 evidence lives in
/root/trader-lab/paper-w2. The existing /root/trader-lab/KILL_SWITCH
stops entries. Review after 20 full sessions. No automatic promotion.
