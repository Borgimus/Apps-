"""W1 and W2. Fixed paper and market-data origins. No account mutations."""

import math
import re
from datetime import datetime, time
from decimal import ROUND_CEILING, Decimal
from time import sleep
from zoneinfo import ZoneInfo

import httpx

ET = ZoneInfo("America/New_York")
PAPER = "https://paper-api.alpaca.markets"
DATA = "https://data.alpaca.markets"
SYMBOL = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9.$^_+/-]{0,31}")


def now_et():
    return datetime.now(ET)


def stamp(value):
    dt = datetime.fromisoformat(value)
    if dt.tzinfo is None:
        raise ValueError("Naive market timestamp")
    return dt.astimezone(ET)


class Client:
    def __init__(self, env, transport=None):
        key, secret = env.get("ALPACA_API_KEY", ""), env.get("ALPACA_SECRET_KEY", "")
        if (
            not key.startswith("PK")
            or not secret
            or env.get("LIVE_TRADING_ENABLED", "").lower() != "false"
            or env.get("BROKER") != "alpaca"
            or env.get("ALPACA_BASE_URL", PAPER).rstrip("/") != PAPER
        ):
            raise ValueError("Expected Alpaca paper configuration")
        self.http = httpx.Client(
            headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret},
            trust_env=False,
            follow_redirects=False,
            timeout=8,
            transport=transport,
        )

    def get(self, path, **params):
        return (
            self.http.get(PAPER + "/v2/" + path, params=params)
            .raise_for_status()
            .json()
        )

    def order(self, body):
        return self.http.post(PAPER + "/v2/orders", json=body).raise_for_status().json()

    def cancel(self, order_id):
        if not re.fullmatch(r"[a-zA-Z0-9-]+", order_id):
            raise ValueError("Invalid broker order ID")
        self.http.delete(PAPER + "/v2/orders/" + order_id).raise_for_status()

    def assets(self):
        rows = self.get("assets", status="active", asset_class="us_equity")
        if not isinstance(rows, list):
            raise ValueError("Malformed asset response")  # noqa: TRY004 - reject invalid broker data
        names = {
            x["symbol"]
            for x in rows
            if x["class"] == "us_equity"
            and x["status"] == "active"
            and x["tradable"] is True
        }
        if not names or not all(SYMBOL.fullmatch(s) for s in names):
            raise ValueError("Incomplete or malformed equity list")
        return sorted(names)

    def snapshots(self, names):
        res = self.http.get(
            DATA + "/v2/stocks/snapshots",
            params={"symbols": ",".join(names), "feed": "iex"},
        )
        rows = res.raise_for_status().json()
        if not isinstance(rows, dict) or set(rows) - set(names):
            raise ValueError("Unexpected snapshot symbols")
        return rows


def candidate(row, at):
    try:
        d, m, q = row["dailyBar"], row["minuteBar"], row["latestQuote"]
        if (
            stamp(d["t"]).date() != at.date()
            or stamp(d["t"]) > at
            or not 60 <= (at - stamp(m["t"])).total_seconds() <= 150
            or not 0 <= (at - stamp(q["t"])).total_seconds() <= 30
        ):
            return None
        raw = [d["o"], d["v"], m["o"], m["c"], q["bp"], q["ap"]]
        if not all(type(v) in (int, float) and math.isfinite(v) and v > 0 for v in raw):
            return None
        opening, volume, first, close, bid, ask = raw
        if (
            not 5 <= ask <= 1000
            or not 0 <= (ask - bid) / bid <= 0.003
            or not 1.003 <= close / opening <= 1.03
            or close <= first
            or abs(ask / close - 1) > 0.005
            or volume * close < 100_000
        ):
            return None
        limit = Decimal(str(ask)).quantize(Decimal(".01"), rounding=ROUND_CEILING)
        return {
            "limit": str(limit),
            "turnover": volume * close,
            "change_pct": round((close / opening - 1) * 100, 3),
            "bid": bid,
            "ask": ask,
            "quote_at": q["t"],
            "bar_at": m["t"],
        }
    except (KeyError, TypeError, ValueError, OverflowError):
        return None


def sweep(api, names, clock=now_et, pause=sleep, progress=None):
    """No truncation or trading on a partial sweep. Recheck before submitting."""
    rows = []
    count = 0
    for i in range(0, len(names), 120):
        chunk = names[i : i + 120]
        if i:
            pause(0.55)
        data = api.snapshots(chunk)
        at = clock()
        count += sum(bool(v) for v in data.values())
        for s, row in data.items():
            item = candidate(row, at)
            if item:
                rows.append({"symbol": s, **item})
        if progress:
            progress(
                {
                    "universe": len(names),
                    "requested": i + len(chunk),
                    "received": count,
                    "eligible": len(rows),
                }
            )
    return sorted(rows, key=lambda x: (-x["turnover"], x["symbol"]))


def market_open(clock, now):
    return (
        clock["is_open"] is True
        and abs((stamp(clock["timestamp"]) - now).total_seconds()) <= 30
        and time(9, 30) <= now.time() < time(16)
        and stamp(clock["next_close"]) > now
    )
