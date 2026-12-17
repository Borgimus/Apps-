"""Persist intent before submission. Only broker fills establish ownership."""

from datetime import time, timedelta
from decimal import Decimal
import hashlib
import json
from pathlib import Path

from app.operations.monitor import write_json
from .market import SYMBOL, candidate, market_open, now_et, stamp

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
    return min(Decimal(1000), *amounts)


def require_flat(api):
    if api.get("positions") != [] or api.get("orders", status="open", limit=1) != []:
        raise ValueError("Paper account must be flat with no working orders")


def ledger(orders):
    symbol, qty, cost, pnl, started = None, 0, Decimal(0), Decimal(0), None
    for order in orders:
        filled = order["filled"]
        if not filled:
            continue
        price = Decimal(order["price"])
        if order["side"] == "buy":
            if qty:
                raise ValueError("Concurrent positions")
            symbol, qty, cost, started = (
                order["symbol"],
                filled,
                price,
                stamp(order["sent"]),
            )
        else:
            if symbol != order["symbol"] or filled > qty:
                raise ValueError("Unowned paper sale")
            qty -= filled
            pnl += filled * (price - cost)
    return dict(
        symbol=symbol if qty else None,
        qty=qty,
        realized=str(pnl),
        entry=str(cost) if qty else None,
        started=started.isoformat() if qty else None,
    )


class Engine:
    def __init__(self, api, folder, allow, clock=now_et, alert=print):
        self.api, self.folder, self.allow, self.clock, self.alert = (
            api,
            Path(folder),
            allow,
            clock,
            alert,
        )
        self.path = self.folder / "ledger.json"
        self.book = json.loads(self.path.read_text()) if self.path.exists() else {}
        self.orders = self.book.get("orders", [])

    def save(self):
        self.book.update(orders=self.orders, position=ledger(self.orders))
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
                f"Paper {item['symbol']} {item['side']} {row['status']} {qty}/{item['qty']} @ {price or '-'}"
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
        if side == "buy" and (
            not self.allow()
            or not self.entry_window(now)
            or not quote
            or Decimal(quote["limit"]) * qty > 1000
        ):
            raise ValueError("Paper entries disarmed or beyond cap")
        if side == "sell":
            position = ledger(self.orders)
            if symbol != position["symbol"] or position["qty"] != qty:
                raise ValueError("Unowned exit")
        cid = f"w1-{self.book['date']}-{len(self.orders) + 1}-{side}"
        body = dict(
            symbol=symbol,
            side=side,
            qty=str(qty),
            time_in_force="day",
            type="limit" if side == "buy" else "market",
            client_order_id=cid,
        )
        if side == "buy":
            body.update(limit_price=quote["limit"])
        item = dict(
            symbol=symbol,
            side=side,
            qty=qty,
            client_order_id=cid,
            sent=now.isoformat(),
            status="submitting",
            filled=0,
            price=None,
            quote=quote,
            history=[],
        )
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
        if self.orders and self.orders[-1]["status"] not in FINAL:
            last = self.orders[-1]
            row = self.api.get(
                "orders:by_client_order_id", client_order_id=last["client_order_id"]
            )
            self.reconcile(last, row)
            if last["status"] not in FINAL:
                if (
                    last["side"] == "buy"
                    and last["status"] != "pending_cancel"
                    and (closing or (now - stamp(last["sent"])).total_seconds() >= 45)
                ):
                    self.api.cancel(last["broker_id"])
                return "working " + last["side"]

        position = ledger(self.orders)
        actual = self.api.get("positions")
        if self.api.get("orders", status="open", limit=1) != []:
            raise ValueError("Unrecognized working orders")
        if position["qty"]:
            if (
                not isinstance(actual, list)
                or len(actual) != 1
                or actual[0]["symbol"] != position["symbol"]
                or actual[0]["side"] != "long"
                or Decimal(actual[0]["qty"]) != position["qty"]
            ):
                raise ValueError("Paper position mismatch")
            if not opened:
                raise ValueError("Position awaiting open market")
            if closing or now - stamp(position["started"]) >= timedelta(minutes=30):
                if sum(x["side"] == "sell" for x in self.orders) >= 9:
                    raise ValueError("Exit retry limit, check paper account")
                self.submit("sell", position["symbol"], position["qty"])
                return "closing"
            if actual[0].get("current_price") and actual[0].get("unrealized_pl"):
                self.mark = dict(
                    symbol=position["symbol"],
                    mark=actual[0]["current_price"],
                    unrealized=actual[0]["unrealized_pl"],
                )
            return "holding"
        if actual != []:
            raise ValueError("Unmanaged paper exposure")
        if self.book.get("date") != today:
            if self.book:
                write_json(self.folder / (self.book["date"] + ".json"), self.book)
            self.orders = []
            self.book = dict(date=today, account=identity, cohort="W1")
            self.save()
            position = ledger([])
        if not opened or closing or not self.entry_window(now):
            return "flat"
        buys = {o["symbol"] for o in self.orders if o["side"] == "buy"}
        if len(buys) >= 3 or Decimal(position["realized"]) <= -30:
            return "daily limit"
        cash = capacity(account)
        shortlist = [p["symbol"] for p in picks if p["symbol"] not in buys][:20]
        if not shortlist:
            return "scanning"
        fresh = self.api.snapshots(shortlist)
        for symbol in shortlist:
            quote = candidate(fresh.get(symbol), self.clock())
            if not quote:
                continue
            qty = int(cash // Decimal(quote["limit"]))
            if qty > 0 and market_open(clock, self.clock()):
                self.submit("buy", symbol, qty, quote)
                return "entry submitted"
        return "scanning"
