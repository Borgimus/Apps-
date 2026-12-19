"""One-shot paper GET reader. Pipe only to the private handoff process."""

import hashlib
import json
import os
import sys
from datetime import UTC, datetime, timedelta

import httpx

from app.research.w2_handoff import DAYS, ET, require

PAPER = "https://paper-api.alpaca.markets"


def snapshot(env, day, transport=None):
    key, secret = env["ALPACA_API_KEY"], env["ALPACA_SECRET_KEY"]
    require(
        day in DAYS
        and key.startswith("PK")
        and secret
        and env.get("LIVE_TRADING_ENABLED", "").lower() == "false"
        and env.get("BROKER") == "alpaca"
        and env.get("ALPACA_BASE_URL", PAPER).rstrip("/") == PAPER,
        "paper_configuration",
    )
    start = datetime.fromisoformat(day).replace(tzinfo=ET)
    with httpx.Client(
        base_url=PAPER,
        headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": secret},
        trust_env=False,
        follow_redirects=False,
        timeout=10,
        transport=transport,
    ) as client:

        def read(path, **params):
            return client.get("/v2/" + path, params=params).raise_for_status().json()

        identity = read("account")["id"]
        require(isinstance(identity, str) and identity, "invalid_account")
        orders = read(
            "orders",
            status="all",
            after=start.isoformat(),
            until=(start + timedelta(days=1)).isoformat(),
            limit=500,
        )
        positions = read("positions")
        working = read("orders", status="open", limit=1)
        require(
            isinstance(orders, list)
            and isinstance(positions, list)
            and isinstance(working, list),
            "invalid_broker_response",
        )
        fields = (
            "client_order_id",
            "id",
            "symbol",
            "side",
            "qty",
            "status",
            "filled_qty",
            "filled_avg_price",
            "filled_at",
        )
        return {
            "at": datetime.now(UTC).isoformat(),
            "account": hashlib.sha256(identity.encode()).hexdigest(),
            "orders": [{k: row.get(k) for k in fields} for row in orders],
            "positions": [True] * len(positions),
            "open": [True] * len(working),
        }


if __name__ == "__main__":
    if sys.stdout.isatty():
        raise SystemExit("Private pipe required")
    try:
        result = snapshot(os.environ, sys.argv[1])
    except (ValueError, KeyError, TypeError, AttributeError, httpx.HTTPError) as exc:
        detail = (
            f"HTTP {exc.response.status_code}"
            if isinstance(exc, httpx.HTTPStatusError)
            else type(exc).__name__
        )
        print(
            f"Paper snapshot unavailable ({detail}). Retaining local evidence only.",
            file=sys.stderr,
        )
        result = None
    print(json.dumps(result))
