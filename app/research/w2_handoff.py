"""Offline W2 execution evidence. No authentication, network or order adapter."""

import hashlib
import json
import re
from datetime import UTC, datetime, time
from decimal import ROUND_HALF_UP, Decimal
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")
DAYS = ("2026-12-17", "2026-12-18")
FINAL = {"canceled", "expired", "rejected", "filled"}
STATES = FINAL | {
    "submitting",
    "new",
    "accepted",
    "partially_filled",
    "pending_new",
    "pending_cancel",
    "accepted_for_bidding",
}
CENT = Decimal("0.01")


class EvidenceError(ValueError):
    """Only constant, safe reason codes may appear in the operator receipt."""


def require(condition, reason):
    if not condition:
        raise EvidenceError(reason)


def utc(value, day=None):
    dt = datetime.fromisoformat(value)
    require(dt.tzinfo is not None, "naive_timestamp")
    if day:
        require(str(dt.astimezone(ET).date()) == day, "wrong_session")
    return dt.astimezone(UTC).isoformat(timespec="microseconds")


def number(value):
    amount = Decimal(str(value))
    require(
        amount.is_finite()
        and abs(amount) < 10**15
        and amount.as_tuple().exponent >= -30,
        "invalid_number",
    )
    return amount


def count(value):
    require(type(value) is int and value >= 0, "bad_count")
    return value


def symbol(value):
    require(
        re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.$^_+/-]{0,31}", value), "invalid_symbol"
    )
    return value


def read_book(state, day):
    folder = state / "paper-w2"
    archive = folder / f"{day}.json"
    latest = folder / "ledger.json"
    candidates = []
    for path in (archive, latest):
        if path.exists():
            require(not path.is_symlink(), "linked_ledger")
            book = json.loads(path.read_bytes())
            if path == latest and book["date"] != day:
                continue
            require(book["date"] == day and book["cohort"] == "W2", "wrong_ledger")
            candidates.append(book)
    require(candidates, "missing_ledger")
    require(all(b == candidates[0] for b in candidates), "conflicting_ledgers")
    return candidates[0]


def quote(row, day):
    result = {
        key: str(number(row[key]))
        for key in ("limit", "bid", "ask", "change_pct", "turnover")
    }
    result.update({key: utc(row[key], day) for key in ("quote_at", "bar_at")})
    return result


def normalize(book):
    day = book["date"]
    require(re.fullmatch(r"[0-9a-f]{64}", book["account"]), "account_identity")
    seen = set()
    orders = []
    for seq, raw in enumerate(book["orders"], 1):
        side = raw["side"]
        require(
            side in ("buy", "sell")
            and raw["client_order_id"] == f"w2-{day}-{seq}-{side}",
            "order_identity",
        )
        if raw["status"] != "submitting":
            identity = raw["broker_id"]
            require(
                isinstance(identity, str) and identity and identity not in seen,
                "broker_identity",
            )
            seen.add(identity)
        sent = utc(raw["sent"], day)
        qty = count(raw["qty"])
        require(qty > 0, "zero_request")
        history = []
        last = [sent, "submitting", "0", None]
        for at, status, filled, price in raw["history"]:
            at = utc(at)
            require(
                at >= last[0]
                and last[1] not in FINAL
                and status in STATES - {"submitting"},
                "invalid_history",
            )
            require(
                int(last[2]) <= count(filled) <= qty
                and (status != "filled" or qty == filled),
                "invalid_fill",
            )
            require(
                (filled and number(price) > 0) or (not filled and price is None),
                "invalid_price",
            )
            last = [at, status, str(filled), str(number(price)) if filled else None]
            history.append(last)
        require(
            last[1:] == [raw["status"], str(count(raw["filled"])), raw["price"]]
            and (not history or last[0] == utc(raw["updated"])),
            "history_mismatch",
        )
        orders.append(
            {
                "id": f"o{seq:04}",
                "symbol": symbol(raw["symbol"]),
                "side": side,
                "qty": str(qty),
                "sent": sent,
                "status": last[1],
                "filled": last[2],
                "price": last[3],
                "history": history,
                "quote": quote(raw["quote"], day) if raw["quote"] else None,
            }
        )
    return orders


def cents(value):
    return value.quantize(CENT, rounding=ROUND_HALF_UP)


def replay(orders, saved):
    """Reconstruct final quantities in intent order. History entries are cumulative."""
    positions = {}
    attempts, pending = set(), set()
    realized = Decimal(0)
    completed = zero = canceled_partial = 0
    issues = set()
    late = stale = 0
    last_sent = None
    for i, row in enumerate(orders, 1):
        name, qty, requested = row["symbol"], int(row["filled"]), int(row["qty"])
        require(row["id"] == f"o{i:04}" and name not in pending, "duplicate_or_pending")
        sent = datetime.fromisoformat(row["sent"]).astimezone(ET)
        require(last_sent is None or sent >= last_sent, "out_of_sequence")
        last_sent = sent
        price = number(row["price"]) if qty else None
        if row["side"] == "buy":
            require(name not in attempts, "duplicate_buy")
            if (
                len(positions) >= 10
                or len(attempts) >= 30
                or realized <= -30
                or pending
            ):
                issues.add("entry_limit")
            if not time(9, 40) <= sent.time() < time(11, 45):
                issues.add("entry_clock")
            attempts.add(name)
            q = row["quote"]
            if q is None:
                issues.add("missing_quote")
            else:
                limit = number(q["limit"])
                if not 0 < requested * limit <= 1000 or (qty and price > limit):
                    issues.add("limit_violation")
                age = (sent - datetime.fromisoformat(q["quote_at"])).total_seconds()
                bar_age = (sent - datetime.fromisoformat(q["bar_at"])).total_seconds()
                stale += int(not (0 <= age <= 30 and 60 <= bar_age <= 150))
            if qty:
                positions[name] = (qty, price, sent)
                canceled_partial += int(row["status"] == "canceled" and qty < requested)
            elif row["status"] in FINAL:
                zero += 1
        else:
            require(row["side"] == "sell" and name in positions, "unowned_exit")
            held, cost, start = positions[name]
            require(
                requested == held and qty <= held and sent >= start,
                "exit_quantity_or_time",
            )
            late += int((sent - start).total_seconds() > 1800)
            if qty:
                realized += qty * (price - cost)
                if held == qty:
                    del positions[name]
                    completed += 1
                else:
                    positions[name] = (held - qty, cost, start)
        if row["status"] not in FINAL:
            pending.add(name)
    slots = len(set(positions) | pending)
    if slots:
        issues.add("not_flat")
    if (
        len(attempts) != saved["attempts"]
        or slots != saved["slots"]
        or {s: q for s, (q, _, _) in positions.items()} != saved["positions"]
    ):
        issues.add("portfolio_mismatch")
    ledger = cents(number(saved["realized"]))
    pnl = cents(realized)
    if pnl != ledger:
        issues.add("pnl_mismatch")
    return {
        "attempts": len(attempts),
        "zero_fill_attempts": zero,
        "completed_trades": completed,
        "canceled_partial_buys": canceled_partial,
        "open_positions": len(positions),
        "working_orders": len(pending),
        "reserved_slots": slots,
        "recomputed_pnl_usd": str(pnl),
        "ledger_pnl_usd": str(ledger),
        "difference_usd": str(pnl - ledger),
        "exit_submissions_over_30m": late,
        "stale_at_submission": stale,
    }, sorted(issues)


def comparison(book, snapshot):
    """Compare all final broker orders, including zero fills. Never export identifiers."""
    if snapshot is None:
        return {"orders_match": None, "flat_now": None, "close_snapshot": None}
    day = book["date"]
    at = utc(snapshot["at"])
    local = datetime.fromisoformat(at).astimezone(ET)
    require(
        str(local.date()) > day
        or (str(local.date()) == day and local.time() >= time(12, 15)),
        "premature_snapshot",
    )
    rows = snapshot["orders"]
    require(isinstance(rows, list) and len(rows) < 500, "truncated_snapshot")
    broker = {r["client_order_id"]: r for r in rows}
    checks = []
    net = {}
    for row in rows:
        require(row["side"] in ("buy", "sell"), "broker_side")
        name = symbol(row["symbol"])
        net[name] = net.get(name, Decimal(0)) + (
            1 if row["side"] == "buy" else -1
        ) * number(row["filled_qty"])
    for seq, item in enumerate(book["orders"], 1):
        row = broker.get(item["client_order_id"])
        same = bool(
            row
            and row["id"] == item.get("broker_id")
            and row["symbol"] == item["symbol"]
            and row["side"] == item["side"]
            and number(row["qty"]) == item["qty"]
            and row["status"] == item["status"]
            and number(row["filled_qty"]) == item["filled"]
            and (
                not item["filled"]
                or number(row["filled_avg_price"]) == number(item["price"])
            )
        )
        checks.append(
            {
                "id": f"o{seq:04}",
                "matched": same,
                "filled_at": utc(row["filled_at"])
                if row and row.get("filled_at")
                else None,
            }
        )
    matched = (
        snapshot["account"] == book["account"]
        and len(rows) == len(broker) == len(checks)
        and all(c["matched"] for c in checks)
    )
    flat = snapshot["positions"] == [] and snapshot["open"] == []
    return {
        "orders_match": matched,
        "broker_orders_net_zero": not any(net.values())
        and all(r["status"] in FINAL for r in rows),
        "observed_at": at,
        "flat_now": flat,
        "close_snapshot": flat if str(local.date()) == day else None,
        "broker_orders": len(rows),
        "orders": checks,
    }


def fingerprint(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for part in iter(lambda: stream.read(65536), b""):
            digest.update(part)
    return digest.hexdigest()


def sweeps(path, day):
    if path.exists():
        with path.open() as stream:
            for line in stream:
                row = json.loads(line)
                metrics = {
                    k: count(row[k])
                    for k in ("universe", "requested", "received", "eligible")
                }
                picks = [
                    dict(symbol=symbol(p["symbol"]), **quote(p, day))
                    for p in row["picks"]
                ]
                require(
                    row["phase"] == "complete"
                    and row["requested"] == row["universe"]
                    and len(picks)
                    == row["eligible"]
                    <= row["received"]
                    <= row["requested"],
                    "incomplete_sweep",
                )
                yield dict(at=utc(row["at"], day), picks=picks, **metrics)
