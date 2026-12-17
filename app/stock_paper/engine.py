"""Persist intent before submission. Only broker fills establish ownership."""

import hashlib
import json
from datetime import time, timedelta
from decimal import Decimal
from pathlib import Path

import httpx

from app.operations.monitor import write_json

from .market import SYMBOL, candidate, market_open, now_et, stamp

COHORT = "W2"
MAX_SLOTS = 10
MAX_ATTEMPTS = 30
MAX_NOTIONAL = Decimal(1000)
LOSS_GATE = Decimal(-30)

FINAL = {"canceled", "expired", "rejected", "filled"}
PENDING = {
    "new",
    "accepted",
    "partially_filled",
    "pending_new",
    "pending_cancel",
    "accepted_for_bidding",
}


def account_id(account):
    if not account.get("id"):
        raise ValueError("No paper account ID")
    return hashlib.sha256(account["id"].encode()).hexdigest()


def capacity(account):
    if (
        account["status"] != "ACTIVE"
        or account["trading_blocked"] is not False
        or account["account_blocked"] is not False
        or account.get("trade_suspended_by_user")
    ):
        raise ValueError("Paper account blocked")
    amounts = [Decimal(str(account[k])) for k in ("cash", "buying_power")]
    if not all(v.is_finite() for v in amounts):
        raise ValueError("Invalid paper balance")
    return min(MAX_NOTIONAL, *amounts)


def require_flat(api):
    if api.get("positions") != [] or api.get("orders", status="open", limit=1) != []:
        raise ValueError("Paper account must be flat with no working orders")


def ledger(orders):
    """Cumulative broker quantities per order, replayed once in intent order."""
    positions = {}
    attempted = set()
    pending = set()
    pnl = Decimal(0)
    for order in orders:
        symbol, qty = order["symbol"], order["filled"]
        if order["status"] not in FINAL:
            if symbol in pending:
                raise ValueError("Multiple working orders on a symbol")
            pending.add(symbol)
        if order["side"] == "buy":
            if symbol in attempted:
                raise ValueError("Duplicate daily entry")
            attempted.add(symbol)
            if qty:
                positions[symbol] = {
                    "qty": qty,
                    "entry": order["price"],
                    "started": order["sent"],
                }
        elif order["side"] == "sell":
            pos = positions.get(symbol)
            if not pos or qty > pos["qty"]:
                raise ValueError("Unowned paper sale")
            if qty:
                pnl += qty * (Decimal(order["price"]) - Decimal(pos["entry"]))
                pos["qty"] -= qty
                if not pos["qty"]:
                    del positions[symbol]
        else:
            raise ValueError("Unknown order side")
    return {
        "positions": positions,
        "realized": str(pnl),
        "attempts": len(attempted),
        "slots": len(set(positions) | pending),
    }


class Engine:
    def __init__(self, api, folder, allow, clock=now_et, alert=None):
        self.api, self.folder, self.allow, self.clock, self.alert = (
            api,
            Path(folder),
            allow,
            clock,
            alert or (lambda item, message: print(message)),
        )
        self.path = self.folder / "ledger.json"
        self.book = json.loads(self.path.read_text()) if self.path.exists() else {}
        if self.book and self.book.get("cohort") != COHORT:
            raise ValueError("Unrecognized paper cohort")
        self.orders = self.book.get("orders", [])

    def save(self):
        self.book.update(orders=self.orders, portfolio=ledger(self.orders))
        write_json(self.path, self.book)

    def reconcile(self, item, row):
        if (
            row["client_order_id"] != item["client_order_id"]
            or row["symbol"] != item["symbol"]
            or row["side"] != item["side"]
            or Decimal(row["qty"]) != item["qty"]
            or row["status"] not in FINAL | PENDING
            or not row["id"]
            or item.get("broker_id", row["id"]) != row["id"]
        ):
            raise ValueError("Unexpected paper order")
        qty = Decimal(row["filled_qty"])
        if not item["filled"] <= qty <= item["qty"] or int(qty) != qty:
            raise ValueError("Invalid filled quantity")
        if row["status"] == "filled" and qty != item["qty"]:
            raise ValueError("Incomplete terminal fill")
        price = Decimal(row["filled_avg_price"]) if qty else None
        if qty and (not price.is_finite() or price <= 0):
            raise ValueError("Missing execution price")
        if (
            row["status"] != item["status"]
            or qty != item["filled"]
            or (qty and str(price) != item["price"])
        ):
            item.update(
                status=row["status"],
                filled=int(qty),
                price=str(price) if qty else None,
                broker_id=row["id"],
                updated=self.clock().isoformat(),
            )
            item["history"].append(
                [item[k] for k in ("updated", "status", "filled", "price")]
            )
            self.save()
            self.alert(
                item,
                f"Paper {item['symbol']} {item['side']} {row['status']} {qty}/{item['qty']} @ {price or '-'}",
            )

    def submit(self, side, symbol, qty, quote=None):
        now = self.clock()
        if (
            side not in ("buy", "sell")
            or not SYMBOL.fullmatch(symbol)
            or qty < 1
            or type(qty) != int
        ):
            raise ValueError("Invalid order")
        portfolio = ledger(self.orders)
        if any(o["symbol"] == symbol and o["status"] not in FINAL for o in self.orders):
            raise ValueError("Working order on this symbol")
        if side == "buy" and (
            portfolio["slots"] >= MAX_SLOTS
            or portfolio["attempts"] >= MAX_ATTEMPTS
            or Decimal(portfolio["realized"]) <= LOSS_GATE
            or any(
                o["symbol"] == symbol or o["status"] not in FINAL for o in self.orders
            )
            or not self.allow()
            or not self.entry_window(now)
            or not quote
            or not 0 < Decimal(quote["limit"]) * qty <= MAX_NOTIONAL
        ):
            raise ValueError("Paper entries disarmed or beyond cap")
        if side == "sell":
            position = portfolio["positions"].get(symbol)
            if not position or position["qty"] != qty:
                raise ValueError("Unowned exit")
        cid = f"w2-{self.book['date']}-{len(self.orders) + 1}-{side}"
        body = {
            "symbol": symbol,
            "side": side,
            "qty": str(qty),
            "time_in_force": "day",
            "type": "limit" if side == "buy" else "market",
            "client_order_id": cid,
        }
        if side == "buy":
            body.update(limit_price=quote["limit"])
        item = {
            "symbol": symbol,
            "side": side,
            "qty": qty,
            "client_order_id": cid,
            "sent": now.isoformat(),
            "status": "submitting",
            "filled": 0,
            "price": None,
            "quote": quote,
            "history": [],
        }
        self.orders.append(item)
        self.save()
        self.reconcile(item, self.api.order(body))

    @staticmethod
    def entry_window(at):
        return time(9, 40) <= at.time() < time(11, 45)

    def tick(self, picks=()):
        self.mark = {}
        now = self.clock()
        today = str(now.date())
        account = self.api.get("account")
        identity = account_id(account)
        if not self.book:
            require_flat(self.api)
            prior = self.api.get(
                "orders",
                status="all",
                limit=500,
                after=now.replace(
                    hour=0, minute=0, second=0, microsecond=0
                ).isoformat(),
            )
            if not isinstance(prior, list) or prior:
                raise ValueError("No journal for existing paper orders")
        if self.book and self.book["account"] != identity:
            raise ValueError("Paper account changed")
        clock = self.api.get("clock")
        opened = market_open(clock, self.clock())
        closing = (
            not self.allow()
            or now.time() >= time(12, 15)
            or self.book.get("date", today) != today
        )
        if opened and stamp(clock["next_close"]) - now < timedelta(minutes=15):
            closing = True
        if opened and stamp(clock["next_close"]) - now < timedelta(minutes=45):
            picks = ()
        # A pending exit must not prevent another stock from reaching its deadline.
        working = {
            o["client_order_id"]: o for o in self.orders if o["status"] not in FINAL
        }
        live = self.api.get("orders", status="open", limit=500)
        if not isinstance(live, list) or any(
            not isinstance(o, dict) or o.get("client_order_id") not in working
            for o in live
        ):
            raise ValueError("Unrecognized working orders")
        opened_by_id = {o["client_order_id"]: o for o in live}
        faults = []
        for cid, item in working.items():
            try:
                row = opened_by_id.get(cid)
                if row is None:
                    row = self.api.get("orders:by_client_order_id", client_order_id=cid)
                self.reconcile(item, row)
                if (
                    item["side"] == "buy"
                    and item["status"] not in FINAL | {"pending_cancel"}
                    and (closing or (now - stamp(item["sent"])).total_seconds() >= 45)
                ):
                    self.api.cancel(item["broker_id"])
            except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                faults.append(exc)

        portfolio = ledger(self.orders)
        positions = portfolio["positions"]
        pending = {
            item["symbol"]: item for item in self.orders if item["status"] not in FINAL
        }
        actual = self.api.get("positions")
        if not isinstance(actual, list) or any(
            not isinstance(p, dict) or not p.get("symbol") for p in actual
        ):
            raise ValueError("Malformed positions")
        broker = {p["symbol"]: p for p in actual}
        if len(broker) != len(actual) or set(broker) - set(positions) - set(pending):
            raise ValueError("Unmanaged paper exposure")
        marks = {}
        self.mark = {"marks": marks}
        submitted = False
        for symbol, pos in positions.items():
            if symbol in pending:
                continue
            row = broker.get(symbol)
            if not row or row["side"] != "long" or Decimal(row["qty"]) != pos["qty"]:
                faults.append(ValueError("Paper position mismatch"))
                continue
            if not opened:
                raise ValueError("Position awaiting open market")
            if row.get("current_price") and row.get("unrealized_pl"):
                marks[symbol] = {
                    "mark": row["current_price"],
                    "unrealized": row["unrealized_pl"],
                }
            if closing or self.clock() - stamp(pos["started"]) >= timedelta(minutes=30):
                if (
                    sum(
                        o["symbol"] == symbol and o["side"] == "sell"
                        for o in self.orders
                    )
                    >= 9
                ):
                    faults.append(ValueError("Exit retry limit, check paper account"))
                    continue
                try:
                    self.submit("sell", symbol, pos["qty"])
                    submitted = True
                except (httpx.HTTPError, ValueError, KeyError, TypeError) as exc:
                    faults.append(exc)
        if faults:
            raise faults[0]
        if submitted:
            return "closing"
        if pending:
            return "working " + next(iter(pending.values()))["side"]
        if not positions and self.book.get("date") != today:
            if self.book:
                write_json(self.folder / (self.book["date"] + ".json"), self.book)
            self.orders = []
            self.book = {"date": today, "account": identity, "cohort": COHORT}
            self.save()
            portfolio = ledger([])
        if not opened or closing or not self.entry_window(now):
            return "holding" if positions else "flat"
        if (
            portfolio["attempts"] >= MAX_ATTEMPTS
            or Decimal(portfolio["realized"]) <= LOSS_GATE
        ):
            return "holding" if positions else "daily limit"
        if portfolio["slots"] >= MAX_SLOTS:
            return "holding"
        buys = {o["symbol"] for o in self.orders if o["side"] == "buy"}
        shortlist = [p["symbol"] for p in picks if p["symbol"] not in buys][:20]
        if shortlist:
            # One entry at a time, with refreshed paper cash after each confirmed fill.
            if working:
                account = self.api.get("account")
                if account_id(account) != identity:
                    raise ValueError("Paper account changed")
            cash = capacity(account)
            fresh = self.api.snapshots(shortlist)
            for symbol in shortlist:
                quote = candidate(fresh.get(symbol), self.clock())
                if not quote:
                    continue
                qty = int(cash // Decimal(quote["limit"]))
                if qty > 0 and market_open(clock, self.clock()):
                    self.submit("buy", symbol, qty, quote)
                    return "entry submitted"
        return "holding" if positions else "scanning"
