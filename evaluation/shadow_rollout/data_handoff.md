# W2 data handoff for the W3 through W21 research program

**Prepared December 18, 2026 • Execution export implemented • Initial receipts reviewed**

Start here before building the [implementation schedule](implementation_schedule.md).
The first deliverable is a private, reproducible session export. A second operator
must be able to reproduce one session without a broker login. Only W2 retains
its existing Alpaca paper execution path. Every new book must work without
broker credentials, order methods, or write access to W2.

## 1. Establish the source of truth

The owner reported the W2 alert update installed. The runner reference is
`20243d97e1e16c9f1f86f4bb1d8d88ec91354867`. The prior W2 build was
`bac1918cc29bb10345ea6067308c65941f9464aa`. The update changes the
runner only. Read each service's actual working directory and revision and
record them separately. A release pointer alone cannot identify the scanner,
board or historical session. Record unknown versions as unknown.

Paths in the next table are relative to the private VPS directory
`/root/trader-lab/`. Treat all inputs as read-only.

| Input | What to retain | Limitation |
|---|---|---|
| `paper-w2/ledger.json` or `paper-w2/YYYY-MM-DD.json` | Embedded date and cohort, sequence of order intents, submitted quantities, quote, history, cumulative filled quantities and average prices, ending positions, attempts and realized dollars | A date archive is created on rollover. Select one matching source per day and investigate disagreements. |
| Paper broker order and position snapshot | Session orders, executions, terminal states and end positions, privately matched to the W2 journal | Authoritative for broker execution. The exporter accepts a private read-only snapshot. No broker access for simulators. |
| `YYYY-MM-DD.scans.jsonl` | Every completed sweep, times, counts and ranked eligible long candidates | No record of every rejected symbol or complete quote path. |
| `universe.json`, `scan.json`, `sweep.json`, `trader.json` | Same-date roster and final status snapshots when available | Rolling files get replaced. Never label a later roster as an earlier one. |
| `v1/capture.json`, `v1/YYYY-MM-DD.chain.json` if present | Capture outcome, timestamp, feed, valid paired observations and gaps | A status or a SPY observation does not demonstrate full option coverage. |
| Service logs and metrics | Redacted errors, latency, resource peaks, retries and restarts by service | Screenshots and notifications are supporting evidence only. |

Read the [W2 rules](../stock_paper_w2.md), [selection logic](../../app/stock_paper/market.py),
[ledger](../../app/stock_paper/engine.py) and [runner](../../scripts/stock_paper.py).
Preserve the IEX control, ledger, time limits, flags, notification rules, versioned
research protocols, legacy observer and stop switches. Do not rewrite their history.

## 2. Transfer one session

1. **VPS operator** confirms the date in America/New_York, W2 closeout and
   broker status. Snapshot the corresponding files after closeout, before
   rollover where possible. Capture unsettled or interrupted sessions too,
   marking them incomplete. No forced exits or modifications during export.
2. **Exporter** reads a consistent snapshot, checks for changed files during
   the copy, and writes a temporary private bundle. Use decimal strings for
   money and quantities. Store event times in UTC with the Eastern session
   date. Record missing timestamps explicitly. Preserve sequence within a
   timestamp. Never treat the runner's update timestamp as broker fill time.
3. **Exporter** assigns opaque per-session order IDs. Keep the mapping only
   on the VPS. Use an allowlist. Exclude account and credential hashes, broker
   and client IDs, keys, headers, host details, ntfy topics, environment files,
   arming files, raw logs and credentials. Keep raw market data on the VPS
   unless the data agreement explicitly permits transfer.
4. **Research reviewer** checks the [manifest](session_manifest.template.json),
   file sizes, SHA-256 digests, date, source versions, redaction and order totals.
   Import twice into an isolated store. The second pass must add zero records
   and leave the same balances. A changed digest for the same revision is a
   conflict. Quarantine it and issue a linked revision after review.
5. **Owner** receives a redacted acceptance receipt with session ID, bundle
   digest, counts, P&L difference, gaps, replay scope and reviewer decision.
   Keep evidence and backups private. Share only explicitly approved aggregates.
   The repository contains no private session files.

The private layout is `/root/trader-w2-evidence/YYYY-MM-DD/<revision>/`. Store a
manifest and separate files for W2 orders, broker reconciliation, sweep
summaries, source coverage and service health. Add a local market-event archive
and per-book simulation results when available. Write component files first,
hash the finished files, write the manifest last, then atomically rename the
directory. Store its digest outside the bundle. Test a restore before retiring
any original. Never auto-delete unreconciled sessions.

## 3. Reconciliation and acceptance

| Check | Acceptance rule |
|---|---|
| Order identity | One ordered record per intent. Link each cumulative broker update once. Reject duplicates and unknown exposure. |
| Filled quantity | Use the final cumulative filled quantity per order. A canceled buy can own shares. A zero-fill attempt counts toward attempts only. Sum all confirmed exit legs. |
| P&L | For W2, sum sale proceeds less the matching cost of shares sold, using unrounded decimals. Round once for the day. Match the ledger to the cent, before fees. Track fees separately. |
| Closeout | Reconcile open orders and positions to the paper broker. Require no working orders, remaining shares or reserved slots for a clean close. A broker snapshot that is absent stays unverified. |
| Timing | Validate the applicable clock, risk and position rules from the pinned build. Record delayed exits and stale observations. Keep order attempts distinct from completed trades. |
| Outcome | Mark each domain verified, partial, missing or failed. Assign the narrowest supported scope. A reconciled execution ledger can still lack information for a market replay. |

Start with the December 17 and 18 W2 journals. The first includes a
partially filled canceled purchase. The second has one more entry attempt than
closed trades. Verify the order history before assigning a reason. Keep the
owner's reported daily figures private and use them as cross-checks.
If unresolved, record a discrepancy with owner, next action and retry date.
Do not add unreconciled data to a performance comparison.

## 4. Capture the missing evidence prospectively

W2 retains long candidates after filtering. Those logs cannot reconstruct
rejected shorts, historical borrow eligibility, or the quotes needed to simulate
an alternate exit. Missing fields stay null. Do not use today's eligibility
or future bars to reconstruct earlier decisions.

| Record | Minimum new fields |
|---|---|
| Market observations | Feed, symbol, session, sweep and event IDs, exchange time, arrival time, bid and ask with size, completed minute OHLCV, daily open and volume, benchmark observations, missing or stale reason |
| Eligibility at decision | Asset class, tradable, fractionable, marginable, shortable, easy-to-borrow, restriction flags, instrument exclusions, sector map version and source time |
| Decisions | Book, rule and cost model revisions, observation references, decision time, side, rank, score, reason for acceptance or rejection, target and available capital |
| Simulated fills | Order and fill IDs, side, requested and filled amount, timestamps, price, spread, execution assumptions, borrow costs, fees and exit reason. Separate estimates from broker fills. |
| Portfolio and health | Opening and closing equity, cash, reserved buying power, gross and net exposure, realized and open P&L, drawdown, coverage, data age, queue depth, peak RAM, rate limits and restarts |
| Options when authorized | Underlying, actual contract ID, expiry, strike, right, multiplier, time-matched SIP price, OPRA quote and size, implied volatility, Greeks, timestamps and missing-field flags |

Use one shared input per feed. Collect before the long-only filter through a
bounded, nonblocking interface. Keep any required W2 integration behind a
separate reviewed change. Measure IEX and SIP separately. Maintain a short
rolling buffer for broad observations and retain the exact inputs and exit
paths needed to reproduce accepted decisions. If a drop prevents reconstruction,
mark coverage incomplete. The collector must never delay a W2 order or exit.

After 12:15 ET and verified W2 closeout, run one isolated offline simulation worker. Keep its state separate from W2. A private
SQLite database can store journals and checkpoints. Archive larger observations
in compressed, date-partitioned files. Size retention from measured bytes per
session and free space. A full queue, stale feed, disk pressure or worker crash
pauses affected shadows and raises a health alert. Recovery must preserve all
receipts and replay from the last verified checkpoint without duplicate fills.

## 5. Sign-off and next action

| Field | Review status |
|---|---|
| Handoff specification | Revised sequence accepted |
| Private restore | Both baseline receipts report verified digests and unchanged repeat imports on the VPS |
| W2 executions checked against broker | Both order sets reconciled per receipts. See [W2-H1](review_decisions.md#w2-h1) for the limits of this check. |
| Historical short and option replay | Insufficient evidence from W2 alone |
| New observation capture, isolation and load test | Pending |
| Next action | Review actual exit timing and the scope of historical close evidence before owner sign-off |

The receiving implementer records the source revision, accepted dates, supported
scope, outstanding gaps and owner decision in a private receipt. A hold preserves
W2. No receipt authorizes deployment, paid data, leverage or live trading.

## 6. Private handoff

From a clean checkout pinned to the reviewed handoff commit, run
`bash scripts/ops/w2_handoff.sh` on the W2 VPS after 12:15 ET and before
09:00 ET. Use the existing paper environment. The wrapper requires a 2 GiB
disk reserve. It never installs services, changes release pointers, changes
markers or submits orders. Keep private files on the VPS.

The [reader](../../scripts/w2_paper_snapshot.py) makes four GET requests per
uncached date to the fixed paper host. It reads the account, [orders by Eastern
session](https://docs.alpaca.markets/us/reference/getallorders-1), current
positions and open orders. A response at the 500-order cap is ambiguous and
blocks export. Temporary order identifiers and an account fingerprint travel
only through the local pipe. The original ledger remains the private mapping
by order sequence. The [offline process](../../scripts/w2_handoff.py) runs
with an empty environment except PATH. It also supports a local-only run
with empty stdin. It has no trading adapter.

Each date gets its own directory with revision 1, an external SHA-256 file
and a separate aggregate receipt. Component checksums are in the sealed
manifest. Post-seal checks live in the receipt to avoid hashing a changing
manifest. Restore replays execution intents twice in an isolated temporary
SQLite store. Large scans are streamed and checksum-verified. A rerun verifies
the stored receipt and bundle without rereading the broker. To retry after
evidence changes, inspect the first receipt, then run the same command with
argument `2` for a linked revision of both dates. Never overwrite a conflicting
or partial revision. Isolate it for private review. Keep the original digests
in a separate protected location for independent verification.

### Reading the receipt

- A review always starts on HOLD. Each date is attempted even if the first
  fails. The wrapper exits nonzero for exceptions, including an unavailable
  same-day close snapshot. A cached receipt describes its original observation.
- Check broker order agreement, zero net broker fills by symbol, zero open
  exposure, reserved slots, P&L difference, partial cancellations, zero-fill
  statuses and second-import changes. Require restore and digest checks.
  Match reported totals privately. An exit sent over 30 minutes after entry
  is a timing observation including retry legs. Review lag against actual
  service timing. A paper order update time is distinct from a fill time.
- A later snapshot reports current exposure only. Historical matched orders
  can establish their own net change. Record any separate evidence for the
  opening and closing balances or leave historical closeout unverified. Accept
  an execution-only restore separately from qualifying a performance session.
- Rolling records and V1 are summarized only for matching dates. Current
  working revisions and clock/journal preflight indicators appear in the
  private health file. Historical process metrics and exact session commits
  stay unknown unless independently documented. A journal directory alone
  cannot confirm retention. Fees and full quote-path replay are unavailable.
- Only share the printed aggregate lines if approved. Never paste the raw
  snapshot, private bundle, shell environment, service logs or trading keys.
