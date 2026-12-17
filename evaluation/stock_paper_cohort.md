# W1 | Paper execution pilot, December 16, 2026

This new stock pilot measures order handling, data coverage and latency.
It is exploratory. Its outcomes never promote a historical hypothesis or
count toward O1, option or live readiness. No deposit, live URL, account
setting changes, paid feed fallback, short sales or option orders.

Each morning retrieve all active tradable Alpaca US equities, including
ETFs. Scan the entire roster in paced IEX snapshot batches. Record asset
count, requested count, response count and qualifying count. Missing venue
coverage stays missing. Wait for a complete sweep. Among fresh, affordable
stocks ($5 minimum), require a green latest completed minute, daily rise
from open of 0.3% to 3%, at least $100,000 daily IEX dollar turnover,
and bid/ask spread at most 30 bps. Rank by dollar turnover descending,
then ticker ascending. Recheck using a new snapshot before ordering.

Long whole shares only. Cap each buy limit at the rounded-up ask, $1,000
total, available cash and buying power. One slot, three entry attempts
per session, one per symbol, no further entries at $30 realized loss.
No entry before 09:40 or at/after 11:45 ET. Cancel outstanding buys after
45 seconds. Exit confirmed holdings by market order after 30 minutes from
submission or at 12:15 Eastern, whichever comes first. Stop also requests
closeout. No loss cap or guaranteed flat time. Use a dedicated flat paper
account and never mix other orders in it. Unknown fills and unexpected
positions require reconciliation. Never assume a timeout means rejection.

Analyze every new session separately. Preserve timestamped broker statuses,
partial quantities, execution prices, rejected orders and after-close state.
Manual review after 20 full days, with no automatic promotion. Any change to
this rule starts a new pilot version.
