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

## Deployment and rollback

Use the exact verified commit under /root/trader-lab-<full SHA>. Use a clean
checkout with at least 50 commits of history for registration provenance.
Run bash scripts/ops/install_lab.sh --paper as root on the existing Debian
host outside the collection window. Without --paper the installer schedules
research, dashboard and scans only. The paper account must be flat, have
active PK credentials and no unknown orders. No .env data goes in Git.
The original trader-release kill switch must stay in place. Its observer,
cron, journal and 38 names are untouched. W1 has its own marker pinned
to the release and paper key, a separate kill switch and a separate journal.
The installer leaves other checkouts and prior evidence intact. Another
release requires a deliberate migration. It never overwrites an existing
lab release with a different revision.

The board runs at http://<Tailscale IPv4>:8787/ with no application login.
Access is restricted by tailnet reachability and ACLs. Restrict port 8787
to trusted devices. Order details can be seen by peers allowed to connect.
No public bind, broker credentials, account number or write routes.
The dashboard refreshes every three seconds. Execution polls while active,
with minute timers when idle. API latency and throttling can slow updates.
During scanning, the requested total differs from usable coverage. IEX
reports one venue. Some listings including OTC may have no quotes at all.
Each sweep refreshes up to 20 leading eligible symbols before entry.
This limit applies to final quote validation only. An HTTP failure cancels
the incomplete sweep. Record all counts and never simulate missing fills.
Use Alpaca's paper dashboard as the authoritative account view.

Stop new paper entries and request an exit with
`touch /root/trader-lab/KILL_SWITCH`. Keep the execution service and timer
running until the paper account shows no position and no open orders.
A broker or network outage can delay or prevent exits. On ambiguous
submission the runner polls by client ID and never blindly resends. Resolve
persistent mismatches or stranded paper positions in the paper account.
After verifying flat, disable services if needed with
`systemctl disable --now trader-lab-{run,scan,queue,capture,settle}.timer trader-lab-board.service`.
Keep the kill marker and the journal for review. No live order path exists
in W1. To review the last service output use
`journalctl -u 'trader-lab-*' -n 30 --no-pager`.

State stays under /root/trader-lab. The research queue runs one pending
job every half hour outside collection, up to two tries, 288 MiB hard
limit, 50% of one CPU and no swap. Results go in research/ID/attempt.
Use the dashboard and existing ntfy settings. V1 records access failures
at 09:45 and revisits due expiries at 17:05 Eastern. If the OPRA feed is
unavailable, no options returns are inferred. No paid services are ordered.
