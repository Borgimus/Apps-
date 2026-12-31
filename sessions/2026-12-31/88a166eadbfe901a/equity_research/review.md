# Cumulative free-equity research review

As of session: 2026-12-31
Full valid sessions: 43; partial: 1; invalid: 1
Eligible signals in full sessions: 2177
Stage: evidence_review_required
Order placement: disabled. Broker and options P&L: unavailable.

| Strategy | Horizon | Outcomes | Mean gross bps | After assumed 10 bps |
| --- | ---: | ---: | ---: | ---: |
| orb | 5 | 566 | -3.3383 | -13.3383 |
| orb | 15 | 565 | -2.934 | -12.934 |
| orb | 30 | 563 | -2.3418 | -12.3418 |
| vwap_reclaim | 5 | 1595 | 0.1471 | -9.8529 |
| vwap_reclaim | 15 | 1581 | -0.1266 | -10.1266 |
| vwap_reclaim | 30 | 1567 | 1.868 | -8.132 |

| Assumed cost bps | Closed proxies | Unresolved | Proxy net dollars |
| ---: | ---: | ---: | ---: |
| 5 | 121 | 0 | -79.756605 |
| 10 | 121 | 0 | -131.38321 |
| 20 | 121 | 0 | -234.63642 |

## Sessions

| Date | Classification | Eligible signals |
| --- | --- | ---: |
| 2026-10-26 | partial | 30 |
| 2026-10-27 | full_valid | 64 |
| 2026-10-28 | full_valid | 53 |
| 2026-10-29 | full_valid | 46 |
| 2026-10-30 | full_valid | 53 |
| 2026-11-02 | full_valid | 44 |
| 2026-11-03 | full_valid | 51 |
| 2026-11-04 | full_valid | 34 |
| 2026-11-05 | full_valid | 41 |
| 2026-11-06 | full_valid | 43 |
| 2026-11-09 | full_valid | 30 |
| 2026-11-10 | invalid | 70 |
| 2026-11-11 | full_valid | 49 |
| 2026-11-12 | full_valid | 53 |
| 2026-11-13 | full_valid | 45 |
| 2026-11-16 | full_valid | 66 |
| 2026-11-17 | full_valid | 68 |
| 2026-11-18 | full_valid | 47 |
| 2026-11-19 | full_valid | 31 |
| 2026-11-20 | full_valid | 40 |
| 2026-11-23 | full_valid | 38 |
| 2026-11-24 | full_valid | 51 |
| 2026-11-25 | full_valid | 44 |
| 2026-11-27 | full_valid | 40 |
| 2026-11-30 | full_valid | 61 |
| 2026-12-02 | full_valid | 60 |
| 2026-12-03 | full_valid | 42 |
| 2026-12-07 | full_valid | 51 |
| 2026-12-08 | full_valid | 46 |
| 2026-12-09 | full_valid | 57 |
| 2026-12-10 | full_valid | 32 |
| 2026-12-11 | full_valid | 39 |
| 2026-12-14 | full_valid | 58 |
| 2026-12-15 | full_valid | 43 |
| 2026-12-16 | full_valid | 62 |
| 2026-12-17 | full_valid | 43 |
| 2026-12-18 | full_valid | 47 |
| 2026-12-21 | full_valid | 63 |
| 2026-12-22 | full_valid | 68 |
| 2026-12-23 | full_valid | 61 |
| 2026-12-24 | full_valid | 66 |
| 2026-12-28 | full_valid | 69 |
| 2026-12-29 | full_valid | 64 |
| 2026-12-30 | full_valid | 57 |
| 2026-12-31 | full_valid | 57 |

## Limitations

- Completed stock-bar entry/exit proxies with assumed costs; no fills or actual broker P&L.
- One long position, whole shares, no leverage, at most three entries per day. Shorts are excluded because availability is unverified.
- Exit is fixed at 30 minutes. No stop or profit target is inferred from intrabar price ordering.
- The daily realized-loss gate blocks subsequent entries; it is not a guaranteed loss cap.
- Pending slots remain reserved until exit evidence arrives. An unresolved selected outcome blocks subsequent replay exposure.
- Drawdown is based on realized proxy results and excludes unrealized intratrade losses.
- Signals/horizons overlap. Session counts represent market days, not independent trade samples.
- IEX covers one exchange; its volume, VWAP and signals can differ from consolidated data.
- First 20 full sessions are development; the next 10 are a disjoint frozen holdout. Checkpoints never enable orders.
- Five historical full sessions were known when this analysis policy was declared. Their replay is retrospective.
- Positive proxy results do not establish stock or options profitability or paper/live readiness.
