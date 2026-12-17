"""Forward SPY chain observations and expiration economics. No order adapter."""
from datetime import datetime, time, timedelta
import json
import math
from statistics import mean

from app.hypotheses.v1_implied_vs_realized import OpraCollector
from app.research.equity_observer import ET, stamp
from app.research.replay.report import json_write


def pairs(snapshot, spot, calendar, at):
    if not math.isfinite(spot) or spot <= 0:
        raise ValueError("Invalid spot")
    strike = math.ceil(spot - 0.5)
    by_symbol = {r["symbol"]: r for r in snapshot["records"]}
    rows = []
    for day in calendar:
        end = datetime.fromisoformat(day["date"] + "T" + day["close"]).replace(tzinfo=ET)
        if not at < end or (end.date() - at.date()).days > 7:
            continue
        legs = [by_symbol.get(f"SPY{end:%y%m%d}{right}{strike*1000:08}") for right in "CP"]
        row = dict(expiry=end.isoformat(), strike=strike, spot=spot, legs=legs, implied_move=None)
        if all(r and r["quote_valid"] and r["greeks_valid"] and r["feed"] == "opra"
               and 0 <= (at - stamp(r["quote"]["t"])).total_seconds() <= 90 for r in legs):
            years = (end.timestamp() - at.timestamp()) / (365 * 86400)
            row.update(implied_move=mean(r["iv"] for r in legs) * math.sqrt(years),
                       credit=sum(r["quote"]["bp"] for r in legs))
        rows.append(row)
    if not rows:
        raise ValueError("Missing expiration calendar")
    return rows


def economics(row, close):
    if row["implied_move"] is None or close is None:
        return None
    if not math.isfinite(close) or close <= 0:
        raise ValueError("Invalid expiry price")
    movement = abs(math.log(close / row["spot"]))
    return {"close": close, "absolute_log_move": movement,
            "implied_less_absolute_move": row["implied_move"] - movement,
            "bid_less_intrinsic_and_fees_dollars": 100*(row["credit"]-abs(close-row["strike"]))-1.30}


def capture(folder, key, secret, clock, paper_get, data_get):
    at = clock()
    path = folder / f"{at.date()}.chain.json"
    if path.exists() or not time(9, 45) <= at.time() < time(9, 47):
        return "outside capture window or already collected"
    end = at.date() + timedelta(days=7)
    days = paper_get("/calendar", start=str(at.date()), end=str(end))
    if not days or days[0]["date"] != str(at.date()):
        return "market closed"
    collector = OpraCollector(key, secret)
    try:
        chain = collector.snapshot(first_expiry=at.date(), last_expiry=end, observed_clock=clock)
    finally:
        collector.close()
    trade = data_get("/stocks/SPY/trades/latest", feed="sip")["trade"]
    received = clock()
    if received.time() >= time(9, 47) or not 0 <= (received-stamp(trade["t"])).total_seconds() <= 30:
        raise ValueError("Stale SIP observation or missed chain window")
    rows = pairs(chain, float(trade["p"]), days, received)
    count = sum(r["implied_move"] is not None for r in rows)
    json_write(path, dict(at=received.isoformat(), feed="opra", trade=trade, pairs=rows,
                          usable=count, broker_entries_enabled=False))
    return f"{count}/{len(rows)} usable OPRA pairs"


def settle(folder, now, data_get):
    for file in sorted(folder.glob("*.chain.json")):
        result = file.with_suffix(".results.json")
        record = json.loads(file.read_text())
        if result.exists():
            record = json.loads(result.read_text())
        changed = False
        for row in record["pairs"]:
            end = stamp(row["expiry"])
            if (row.get("result") or row["implied_move"] is None
                    or now < end + timedelta(minutes=20)):
                continue
            start = end - timedelta(minutes=1)
            bars = data_get("/stocks/SPY/bars", feed="sip", timeframe="1Min",
                            start=start.isoformat(), end=end.isoformat(), adjustment="raw")["bars"]
            bar = next((b for b in bars or [] if stamp(b["t"]) == start), None)
            row["result"] = economics(row, bar["c"] if bar else None)
            changed = True
        if changed or not result.exists():
            vals = [r["result"] for r in record["pairs"] if r.get("result")]
            record["resolved"] = len(vals)
            record["mean_per_observation_date"] = {
                k: mean(r[k] for r in vals) for k in ("implied_less_absolute_move",
                                                     "bid_less_intrinsic_and_fees_dollars")
            } if vals else None
            json_write(result, record)
