# V1 stage 2 | Forward measurement only

At 09:45 Eastern on market days, request OPRA SPY snapshots expiring in
0 to 7 calendar days using existing entitlements only. Snapshot receipt
must be before 09:47. Record actual arrival, bids, asks, IV and Greeks.
No indicative substitution. Use the nearest whole-dollar strike to the
concurrent SIP SPY trade (lower on ties) for each expiry, require valid
call and put with fresh quotes. Keep missing pairs explicit. Compare their
mean IV times sqrt(calendar years to closing bell) with the absolute
log move to expiration. Separately compare total bid credit less intrinsic
value and assumed $0.65 per leg, per 100-share pair, before assignment,
hedging, financing, taxes or margin. Use actual regular early closes. No
historical IV reconstructed from present chains, no fills, no orders.
Aggregate by observation date, do not count overlapping contracts as
independent. This is descriptive and cannot qualify an order strategy.
