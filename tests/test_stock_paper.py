import json
import subprocess
from datetime import datetime, timedelta

import httpx
import pytest

from app.stock_paper.engine import Engine, ledger
from app.stock_paper.market import ET, Client, candidate, sweep
from scripts import stock_board, stock_paper

NOW = datetime(2026, 12, 16, 10, 1, 20, tzinfo=ET)
ENV = {
    "BROKER": "alpaca",
    "LIVE_TRADING_ENABLED": "false",
    "ALPACA_API_KEY": "PKFAKE",
    "ALPACA_SECRET_KEY": "test",
}
PICK = [{"symbol": "WIDE"}]


def snapshot(at):
    return {
        "dailyBar": {"t": at.replace(hour=0).isoformat(), "o": 100, "v": 10000},
        "minuteBar": {
            "t": (at - timedelta(seconds=80)).isoformat(),
            "o": 100.5,
            "c": 101,
        },
        "latestQuote": {"t": at.isoformat(), "bp": 100.99, "ap": 101.001},
    }


@pytest.mark.parametrize(
    "values",
    [
        {"ALPACA_API_KEY": "AKTEST"},
        {"ALPACA_SECRET_KEY": ""},
        {"LIVE_TRADING_ENABLED": "true"},
        {"BROKER": "other"},
        {"ALPACA_BASE_URL": "https://api.alpaca.markets"},
        {"ALPACA_BASE_URL": "https://paper-api.alpaca.markets.invalid"},
    ],
)
def test_configuration_fails_closed(values):
    with pytest.raises(ValueError):
        Client({**ENV, **values})


def test_full_roster_and_pacing():
    seen, pauses = [], []

    def respond(r):
        assert r.method == "GET"
        if r.url.host == "paper-api.alpaca.markets":
            assert r.url.params["asset_class"] == "us_equity"
            rows = [
                {
                    "symbol": f"X{i}",
                    "class": "us_equity",
                    "tradable": True,
                    "status": "active",
                }
                for i in range(10401)
            ]
            rows += [
                {**rows[0], "symbol": "NO", "tradable": False},
                {**rows[0], "symbol": "BTC", "class": "crypto"},
            ]
            return httpx.Response(200, json=rows)
        assert r.url.host == "data.alpaca.markets" and r.url.params["feed"] == "iex"
        names = r.url.params["symbols"].split(",")
        assert len(names) <= 120
        seen.extend(names)
        return httpx.Response(200, json={names[-1]: snapshot(NOW)})

    api = Client(ENV, httpx.MockTransport(respond))
    roster = api.assets()
    picks = sweep(api, roster, lambda: NOW, pauses.append)
    assert len(roster) == 10401 and roster == seen and len(picks) == 87
    assert len(pauses) == 86


@pytest.mark.parametrize(
    "field,change",
    [
        ("dailyBar", {"v": 0}),
        ("dailyBar", {"o": 110}),
        ("minuteBar", {"t": NOW.isoformat()}),
        ("latestQuote", {"bp": 83}),
        ("latestQuote", {"ap": float("nan")}),
        ("latestQuote", {"t": (NOW - timedelta(minutes=1)).isoformat()}),
    ],
)
def test_unusable_data_is_excluded(field, change):
    row = snapshot(NOW)
    row[field].update(change)
    assert candidate(row, NOW) is None


class Paper:
    def __init__(self):
        self.at = NOW
        self.open = True
        self.orders = []
        self.pos = []
        self.armed = True
        self.cancelled = []
        self.pending = []
        self.account = {
            "id": "sim",
            "status": "ACTIVE",
            "cash": "2000",
            "buying_power": "5000",
            "trading_blocked": False,
            "account_blocked": False,
        }
        self.response = "new"

    def get(self, path, **params):
        if path == "account":
            return self.account
        if path == "clock":
            return {
                "is_open": self.open,
                "timestamp": self.at.isoformat(),
                "next_close": self.at.replace(hour=16).isoformat(),
            }
        if path == "positions":
            return self.pos
        if path == "orders":
            return self.pending
        assert (
            path == "orders:by_client_order_id"
            and params["client_order_id"] == self.orders[-1]["client_order_id"]
        )
        return self.orders[-1]

    def snapshots(self, names):
        return {s: snapshot(self.at) for s in names}

    def order(self, body):
        self.orders.append(
            {**body, "id": str(len(self.orders)), "status": "new", "filled_qty": "0"}
        )
        if self.response == "timeout":
            raise httpx.ReadTimeout("lost")
        if self.response == "rejected":
            self.orders[-1]["status"] = "rejected"
        return self.orders[-1]

    def cancel(self, oid):
        self.cancelled.append(oid)

    def fill(self, qty, price="101", status="filled"):
        x = self.orders[-1]
        x.update(filled_avg_price=price, filled_qty=str(qty), status=status)
        remaining = qty if x["side"] == "buy" else int(self.pos[0]["qty"]) - qty
        self.pos = (
            [{"symbol": x["symbol"], "side": "long", "qty": str(remaining)}]
            if remaining
            else []
        )

    def start(self, root):
        return Engine(self, root, lambda: self.armed, lambda: self.at)


def test_partial_cancel_restart_and_exit(tmp_path):
    api = Paper()
    e = api.start(tmp_path)
    assert e.tick(PICK) == "entry submitted"
    assert api.orders[0]["qty"] == "9" and api.orders[0]["limit_price"] == "101.01"
    api.fill(4, status="partially_filled")
    api.at += timedelta(seconds=46)
    assert e.tick(PICK) == "working buy" and api.cancelled == ["0"]
    api.fill(4, status="canceled")
    assert api.start(tmp_path).tick(PICK) == "holding"
    api.at += timedelta(minutes=30)
    assert api.start(tmp_path).tick(PICK) == "closing"
    assert api.orders[-1]["side"] == "sell" and api.orders[-1]["qty"] == "4"
    api.fill(4, "103")
    assert api.start(tmp_path).tick(PICK) == "scanning"
    assert ledger(api.start(tmp_path).orders)["realized"] == "8"
    assert len(api.orders) == 2


def test_timeout_and_kill(tmp_path):
    api = Paper()
    api.response = "timeout"
    with pytest.raises(httpx.ReadTimeout):
        api.start(tmp_path).tick(PICK)
    api.response = "new"
    assert api.start(tmp_path).tick(PICK) == "working buy" and len(api.orders) == 1
    api.fill(9)
    api.armed = False
    assert api.start(tmp_path).tick(PICK) == "closing"
    assert api.orders[-1]["type"] == "market"
    api.fill(9)
    assert api.start(tmp_path).tick(PICK) == "flat"


def test_no_other_account_orders(tmp_path):
    api = Paper()
    api.armed = False
    assert api.start(tmp_path).tick(PICK) == "flat"
    api.armed = True
    api.open = False
    assert api.start(tmp_path).tick(PICK) == "flat"
    api.open = True
    api.pending = ["other"]
    with pytest.raises(ValueError):
        api.start(tmp_path).tick(PICK)
    api.pending = []
    api.pos = [{"symbol": "WIDE", "qty": "5", "side": "long"}]
    with pytest.raises(ValueError):
        api.start(tmp_path).tick(PICK)
    assert not api.orders


def test_risk_gates_and_clock(tmp_path):
    api = Paper()
    api.account["cash"] = "220"
    assert api.start(tmp_path).tick(PICK) == "entry submitted"
    assert api.orders[0]["qty"] == "2"
    api.fill(2)
    api.at += timedelta(minutes=31)
    assert api.start(tmp_path).tick() == "closing"
    api.fill(2, "85")
    assert api.start(tmp_path).tick([{"symbol": "NEW"}]) == "daily limit"
    api.at = api.at.replace(hour=12)
    assert api.start(tmp_path).tick(PICK) == "flat"


def test_rejected_cap(tmp_path):
    api = Paper()
    api.response = "rejected"
    for i in range(30):
        s = f"TEST{i}"
        api.start(tmp_path).tick([{"symbol": s}])
    assert api.start(tmp_path).tick(PICK) == "daily limit"
    assert len(api.orders) == 30


def test_stop_and_no_arm_default(tmp_path, monkeypatch):
    for name in ("ROOT", "STATE", "OLD"):
        (tmp_path / name).mkdir()
        monkeypatch.setattr(stock_paper, name, tmp_path / name)
    monkeypatch.setattr(stock_paper, "LEGACY_ARM", tmp_path / "legacy_marker")
    monkeypatch.setattr(stock_paper, "ARM", tmp_path / "enabled")
    (stock_paper.OLD / "KILL_SWITCH").touch()
    assert not stock_paper.allowed({})
    stock_paper.ARM.write_text('{"key":"paper"}')
    assert not stock_paper.allowed({"key": "changed"})
    assert stock_paper.allowed({"key": "paper"})
    stock_paper.LEGACY_ARM.touch()
    assert not stock_paper.allowed({"key": "paper"})
    stock_paper.LEGACY_ARM.unlink()
    (stock_paper.STATE / "KILL_SWITCH").touch()
    assert not stock_paper.allowed({"key": "paper"})


def test_redaction_and_units(tmp_path):
    api = Paper()
    api.start(tmp_path / "paper-w2").tick(PICK)
    view = stock_board.summary(tmp_path)
    assert view["orders"][0]["symbol"] == "WIDE" and "account" not in json.dumps(view)
    subprocess.run(
        ["bash", "scripts/ops/install_lab.sh", "--render", str(tmp_path)], check=True
    )
    assert "MemoryMax=288M" in (tmp_path / "trader-lab-queue.service").read_text()
    assert "America/New_York" in (tmp_path / "trader-lab-run.timer").read_text()
    assert all("enable-paper" not in x.read_text() for x in tmp_path.glob("*.service"))


def test_post_only_to_paper_and_no_redirect():
    def respond(req):
        assert req.url.host == "paper-api.alpaca.markets"
        return httpx.Response(307, headers={"Location": "https://example.com"})

    with pytest.raises(httpx.HTTPStatusError):
        Client(ENV, httpx.MockTransport(respond)).order({})


def test_trigger_uses_only_complete_sweeps_and_daily_roster(tmp_path, monkeypatch):
    api = Paper()
    monkeypatch.setattr(stock_paper, "STATE", tmp_path)
    monkeypatch.setattr(stock_paper, "now_et", lambda: NOW)

    def roster():
        return ["SPY", "WIDE"]

    api.assets = roster
    monkeypatch.setattr(
        stock_paper,
        "sweep",
        lambda a, names, progress: sweep(a, names, lambda: NOW, progress=progress),
    )
    stock_paper.scan(api)
    data = json.loads((tmp_path / "sweep.json").read_text())
    assert data["requested"] == 2 and data["eligible"] == 2
    api.assets = lambda: pytest.fail("Daily master already present")
    stock_paper.scan(api)


def test_account_change_and_overreported_fill_block(tmp_path):
    api = Paper()
    engine = api.start(tmp_path)
    engine.tick(PICK)
    api.account["id"] = "replacement"
    with pytest.raises(ValueError, match="account changed"):
        engine.tick()
    api.account["id"] = "sim"
    api.fill(20)
    with pytest.raises(ValueError, match="quantity"):
        engine.tick()
    assert len(api.orders) == 1


def test_force_exit_before_observer_finish(tmp_path):
    api = Paper()
    api.at = api.at.replace(hour=11, minute=44)
    engine = api.start(tmp_path)
    engine.tick(PICK)
    api.fill(9)
    api.at = api.at.replace(hour=12, minute=15)
    assert engine.tick() == "closing"
    api.fill(9)
    assert engine.tick() == "flat"
    assert engine.book["portfolio"]["positions"] == {}


def test_close_only_confirmed_owned_qty(tmp_path):
    api = Paper()
    engine = api.start(tmp_path)
    engine.tick(PICK)
    api.fill(9)
    api.pos[0]["qty"] = "10"
    api.armed = False
    with pytest.raises(ValueError, match="position mismatch"):
        engine.tick()
    assert len(api.orders) == 1


class PortfolioPaper(Paper):
    def __init__(self):
        super().__init__()
        self.account["cash"] = "25000"
        self.account["buying_power"] = "25000"

    def get(self, path, **params):
        if path == "orders:by_client_order_id":
            return next(
                o
                for o in self.orders
                if o["client_order_id"] == params["client_order_id"]
            )
        if path == "orders" and params["status"] == "open":
            return [
                o for o in self.orders if o["status"] in ("new", "partially_filled")
            ]
        return super().get(path, **params)

    def complete(self, i=-1, qty=None, price="101", status="filled"):
        order = self.orders[i]
        qty = int(order["qty"]) if qty is None else qty
        delta = qty - int(order["filled_qty"])
        order.update(status=status, filled_qty=str(qty), filled_avg_price=price)
        positions = {p["symbol"]: int(p["qty"]) for p in self.pos}
        sym = order["symbol"]
        positions[sym] = positions.get(sym, 0) + (
            delta if order["side"] == "buy" else -delta
        )
        self.pos = [
            {
                "symbol": s,
                "qty": str(q),
                "side": "long",
                "current_price": price,
                "unrealized_pl": "0",
            }
            for s, q in positions.items()
            if q
        ]


POOL = [{"symbol": f"ST{i}"} for i in range(35)]


def test_ten_concurrent_three_rounds_and_daily_cap(tmp_path):
    api = PortfolioPaper()
    root = tmp_path / "paper-w2"
    for round_index in range(3):
        for count in range(10):
            engine = api.start(root)
            assert engine.tick(POOL) == "entry submitted"
            assert engine.book["portfolio"]["slots"] == count + 1
            assert api.orders[-1]["symbol"] == f"ST{10 * round_index + count}"
            api.complete()
        engine = api.start(root)
        assert engine.tick(POOL) == "holding"
        assert len(api.pos) == 10 and len(engine.mark["marks"]) == 10
        assert stock_board.summary(tmp_path)["portfolio"]["slots"] == 10
        assert len(api.orders) == round_index * 20 + 10
        api.at += timedelta(minutes=30)
        assert engine.tick(POOL) == "closing"
        assert len(api.orders) == (round_index + 1) * 20
        assert api.start(root).tick(POOL) == "working sell"
        for i in range(-10, 0):
            api.complete(i)
        assert not api.pos
    assert api.start(root).tick(POOL) == "daily limit"
    assert len(api.orders) == 60
    assert len({o["client_order_id"] for o in api.orders}) == 60
    assert len({o["symbol"] for o in api.orders}) == 30
    api.at = NOW + timedelta(days=1)
    assert api.start(root).tick(POOL) == "flat"  # archive before entering
    assert api.start(root).tick(POOL) == "entry submitted"
    assert api.orders[-1]["symbol"] == "ST0"
    assert (root / "2026-12-16.json").is_file()


def test_overlapping_exits_partial_fills_and_stop(tmp_path):
    api = PortfolioPaper()
    e = api.start(tmp_path)
    e.tick(POOL)
    api.complete()
    api.at += timedelta(minutes=10)
    e.tick(POOL)
    api.complete()
    assert e.tick([]) == "holding"
    api.at += timedelta(minutes=20)
    assert e.tick(POOL) == "closing"
    assert api.orders[-1]["symbol"] == "ST0"
    api.complete(qty=2, price="99", status="partially_filled")
    api.armed = False
    assert api.start(tmp_path).tick(POOL) == "closing"
    assert api.orders[-1]["symbol"] == "ST1"
    api.complete(-2, qty=2, price="99", status="canceled")
    api.complete(-1, price="102")
    assert api.start(tmp_path).tick(POOL) == "closing"
    assert api.orders[-1]["symbol"] == "ST0" and api.orders[-1]["qty"] == "7"
    api.complete(price="100")
    e = api.start(tmp_path)
    assert e.tick(POOL) == "flat"
    assert e.book["portfolio"] == {
        "positions": {},
        "realized": "-2",
        "slots": 0,
        "attempts": 2,
    }


def test_loss_gate_keeps_position_managed(tmp_path):
    api = PortfolioPaper()
    e = api.start(tmp_path)
    e.tick(POOL)
    api.complete()
    api.at += timedelta(minutes=5)
    e.tick(POOL)
    api.complete()
    api.at += timedelta(minutes=25)
    assert e.tick(POOL) == "closing"
    api.complete(price="97")
    assert e.tick(POOL) == "holding"
    api.at += timedelta(minutes=5)
    assert e.tick(POOL) == "closing"
    api.complete()
    assert e.tick(POOL) == "daily limit"
    assert len(api.orders) == 4


def test_working_buy_does_not_block_older_exit(tmp_path):
    api = PortfolioPaper()
    e = api.start(tmp_path)
    e.tick(POOL)
    api.complete()
    api.at += timedelta(minutes=29, seconds=50)
    assert e.tick(POOL) == "entry submitted"
    api.at += timedelta(seconds=11)
    assert e.tick(POOL) == "closing"
    assert api.orders[-1]["symbol"] == "ST0"
    assert e.book["portfolio"]["slots"] == 2
    api.complete()
    api.complete(-2, qty=1, status="partially_filled")
    api.at += timedelta(seconds=35)
    assert e.tick(POOL) == "working buy"
    assert api.cancelled == ["1"]
    assert e.book["portfolio"]["slots"] == 1


def test_one_timed_out_exit_does_not_block_others(tmp_path):
    api = PortfolioPaper()
    for _ in range(3):
        api.start(tmp_path).tick(POOL)
        api.complete()
    api.response = "timeout"
    api.armed = False
    with pytest.raises(httpx.ReadTimeout):
        api.start(tmp_path).tick(POOL)
    assert len(api.orders) == 6
    assert api.start(tmp_path).tick(POOL) == "working sell"
    assert len(api.orders) == 6


def test_retry_upgrade_checks_for_orders_even_after_rollback(tmp_path, monkeypatch):
    api = Paper()
    api.assets = lambda: ["SPY"]
    for name in ("STATE", "OLD", "ROOT"):
        monkeypatch.setattr(stock_paper, name, tmp_path)
    monkeypatch.setattr(stock_paper, "ARM", tmp_path / "marker")
    monkeypatch.setattr(stock_paper, "LEGACY_ARM", tmp_path / "legacy")
    monkeypatch.setattr(stock_paper, "now_et", lambda: NOW)
    monkeypatch.setattr(stock_paper, "OLD", tmp_path / "original")
    stock_paper.OLD.mkdir()
    (stock_paper.OLD / "KILL_SWITCH").touch()
    stock_paper.check(api, {"cohort": "W2"}, True)
    stock_paper.ARM.write_text('{"cohort":"W1"}')
    read = api.get

    def history(path, **params):
        if path == "orders" and params["status"] == "all":
            return [{"symbol": "WIDE", "status": "filled"}]
        return read(path, **params)

    api.get = history
    with pytest.raises(ValueError, match="orders today"):
        stock_paper.check(api, {"cohort": "W2"}, True)
    assert json.loads(stock_paper.ARM.read_text()) == {"cohort": "W1"}


@pytest.mark.parametrize(
    ("symbol", "qty", "entry", "exit_price", "expected"),
    [
        ("GOOGL", 3, "272.676667", "275.99", "+$9.94 (+1.22%)"),
        ("SOXX", 5, "145.13", "144.776", "-$1.77 (-0.24%)"),
        ("FLAT", 1, "20", "20", "$0.00 (0.00%)"),
        ("ROUND", 1, "20", "19.99999", "$0.00 (0.00%)"),
    ],
)
def test_trade_message(symbol, qty, entry, exit_price, expected):
    buy = {
        "side": "buy",
        "symbol": symbol,
        "filled": qty,
        "price": entry,
        "sent": NOW.isoformat(),
        "status": "canceled" if symbol == "SOXX" else "filled",
    }
    sell = {
        "side": "sell",
        "symbol": symbol,
        "filled": qty,
        "price": exit_price,
        "status": "filled",
    }
    orders = [
        {**buy, "symbol": "OTHER"},
        buy,
        {**sell, "symbol": "OTHER", "price": "10"},
        sell,
    ]
    assert stock_paper.trade_message(orders, buy, "buy") == "buy"
    message = stock_paper.trade_message(orders, sell, "sell")
    assert message.startswith(f"W2 Paper {symbol} closed | P&L {expected}\n")
    assert f"{qty} share" in message and "Before fees" in message


def test_ntfy_split_exit_restart(tmp_path, monkeypatch):
    api = PortfolioPaper()
    folder = tmp_path / "paper-w2"
    engine = api.start(folder)
    engine.tick(PICK)
    api.complete(qty=5, price="100", status="canceled")
    api.armed = False
    assert engine.tick() == "closing"
    api.complete(qty=2, price="99", status="partially_filled")
    assert engine.tick() == "working sell"
    api.complete(qty=2, price="99", status="canceled")

    # Restart with 2 shares sold and 3 still held. The final exit gains $6,
    # and the earlier sale lost $2. Report the combined trade exactly once.
    monkeypatch.setattr(stock_paper, "STATE", tmp_path)
    monkeypatch.setattr(stock_paper, "allowed", lambda signature: False)
    monkeypatch.setattr(stock_paper, "latest_picks", list)
    monkeypatch.setattr(
        stock_paper,
        "Engine",
        lambda *args, **kw: Engine(*args, clock=lambda: api.at, **kw),
    )
    monkeypatch.setattr(
        stock_paper.time, "sleep", lambda seconds: api.complete(price="102")
    )
    messages = []

    class Deliveries:
        def submit(self, fn, root, code, message):
            assert fn is stock_paper.notify and root == tmp_path
            messages.append((code, message))

    stock_paper.run(api, {}, Deliveries())
    stock_paper.run(api, {}, Deliveries())
    assert len(messages) == 3
    assert "sell canceled" in messages[0][1] and "sell new" in messages[1][1]
    assert all("P&L" not in msg for _, msg in messages[:-1])
    assert messages[-1][0].endswith("_sell_filled_3")
    assert messages[-1][1] == (
        "W2 Paper WIDE closed | P&L +$4.00 (+0.80%)\n"
        "5 shares | Avg buy $100.0000 | Avg sell $100.8000 | Before fees"
    )
