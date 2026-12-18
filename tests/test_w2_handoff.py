import hashlib
import json
import sqlite3

import httpx
import pytest

from app.research import w2_bundle as bundle
from app.research.w2_handoff import DAYS, EvidenceError, normalize, read_book
from app.stock_paper.engine import ledger
from scripts import w2_paper_snapshot as reader

DAY = DAYS[0]
IDENTITY = hashlib.sha256(b"sensitive-account").hexdigest()


def at(clock):
    return DAY + "T" + clock + "-05:00"


def save(path, payload):
    path.write_text(json.dumps(payload) + "\n")


def intent(n, side, name, qty, filled, price, status, clock):
    stamp = at(clock)
    quote = None
    if side == "buy":
        quote = {
            "limit": "10.01",
            "bid": 10,
            "ask": 10.01,
            "turnover": 159000.5,
            "change_pct": 0.7,
            "quote_at": at("09:40:00"),
            "bar_at": at("09:39:00"),
            "ignored": "sensitive",
        }
    return {
        "symbol": name,
        "side": side,
        "qty": qty,
        "filled": filled,
        "price": price,
        "status": status,
        "client_order_id": f"w2-{DAY}-{n}-{side}",
        "broker_id": f"sensitive-id-{n}",
        "sent": stamp,
        "updated": stamp,
        "history": [[stamp, status, filled, price]],
        "quote": quote,
    }


@pytest.fixture
def sample(tmp_path):
    folder = tmp_path / "state" / "paper-w2"
    folder.mkdir(parents=True)
    orders = [
        intent(1, "buy", "ABC", 7, 5, "10.001", "canceled", "09:40:01"),
        intent(2, "buy", "DEF", 2, 0, None, "expired", "09:40:09"),
        intent(3, "sell", "ABC", 5, 3, "11.002", "canceled", "10:10:02"),
        intent(4, "sell", "ABC", 2, 2, "11.003", "filled", "10:10:07"),
    ]
    orders[0]["history"].insert(0, [at("09:40:01"), "partially_filled", 3, "10"])
    book = {
        "date": DAY,
        "cohort": "W2",
        "account": IDENTITY,
        "orders": orders,
        "portfolio": ledger(orders),
    }
    save(folder / f"{DAY}.json", book)
    save(folder / "ledger.json", dict(book, date=DAYS[1]))
    save(folder.parent / "universe.json", {"date": DAYS[1], "symbols": ["LATER"]})
    save(
        folder.parent / f"{DAY}.scans.jsonl",
        {
            "at": at("09:40:00"),
            "phase": "complete",
            "universe": 100,
            "requested": 100,
            "received": 80,
            "eligible": 1,
            "picks": [dict(symbol="ABC", **orders[0]["quote"])],
        },
    )
    rows = [
        {
            "client_order_id": o["client_order_id"],
            "id": o["broker_id"],
            "side": o["side"],
            "symbol": o["symbol"],
            "qty": str(o["qty"]),
            "status": o["status"],
            "filled_qty": str(o["filled"]),
            "filled_avg_price": o["price"],
        }
        for o in orders
    ]
    snap = {
        "account": IDENTITY,
        "orders": rows,
        "at": at("13:30:00"),
        "positions": [],
        "open": [],
    }
    return folder.parent, tmp_path / "private", snap


def test_round_trip(sample):
    state, root, snap = sample
    original = {p: p.read_bytes() for p in state.rglob("*") if p.is_file()}
    receipt = bundle.export(state, root, DAY, snap)
    assert all(p.read_bytes() == data for p, data in original.items())
    assert receipt["second_import_changes"] == 0 and receipt["restore_passed"]
    assert receipt["attempts"] == 2 and receipt["completed_trades"] == 1
    assert (
        receipt["zero_fill_statuses"] == ["expired"]
        and receipt["canceled_partial_buys"] == 1
    )
    assert (
        receipt["recomputed_pnl_usd"] == "5.01" and receipt["difference_usd"] == "0.00"
    )
    assert (
        receipt["issues"] == []
        and receipt["broker_orders_match"]
        and not receipt["market_replay"]
    )
    assert receipt["decision"] == "HOLD"
    assert bundle.export(state, root, DAY) == dict(receipt, cached=True)
    archive = root / DAY / "1"
    contents = "".join(p.read_text() for p in archive.iterdir())
    for value in [
        "sensitive",
        IDENTITY,
        "w2-2026",
        "LATER",
        "client_order_id",
        "broker_id",
    ]:
        assert value not in contents
    assert "14:40:01.000000+00:00" in contents
    assert "partially_filled" in contents
    assert not archive.stat().st_mode & 0o077


def test_versions(sample):
    state, root, snap = sample
    one = bundle.export(state, root, DAY)
    assert "broker_missing" in one["issues"]
    snap["at"] = at("14:00:00").replace(DAY, DAYS[1])
    two = bundle.export(state, root, DAY, snap, revision=2)
    assert two["broker_orders_match"] and two["same_day_flat"] is None
    assert "no_same_day_close_snapshot" in two["issues"]
    assert (
        json.loads((root / DAY / "2/manifest.json").read_bytes())["supersedes_sha256"]
        == one["sha256"]
    )
    db = sqlite3.connect(":memory:")
    try:
        bundle.restore(root / DAY / "1", one["sha256"], db)
        other = root.parent / "other"
        changed = bundle.export(state, other, DAY, snap)
        with pytest.raises(EvidenceError, match="revision_conflict"):
            bundle.restore(other / DAY / "1", changed["sha256"], db)
    finally:
        db.close()


@pytest.mark.parametrize("name", ["manifest.json", *bundle.FILES])
def test_tamper(sample, name):
    state, root, snap = sample
    bundle.export(state, root, DAY, snap)
    (root / DAY / "1" / name).write_text("{}")
    with pytest.raises(EvidenceError, match="digest"):
        bundle.export(state, root, DAY, snap)


def test_stale_and_conflict(sample):
    state, _, _ = sample
    current = state / "paper-w2/ledger.json"
    archive = state / f"paper-w2/{DAY}.json"
    book = json.loads(archive.read_bytes())
    save(current, dict(book, orders=[]))
    with pytest.raises(EvidenceError, match="conflicting"):
        read_book(state, DAY)
    archive.unlink()
    save(current, dict(book, date=DAYS[1]))
    with pytest.raises(EvidenceError, match="missing"):
        read_book(state, DAY)


@pytest.mark.parametrize(
    "bad", ["client", "duplicate", "decrease", "naive", "negative", "invalid"]
)
def test_invalid_intent(sample, bad):
    book = read_book(sample[0], DAY)
    a, b = book["orders"][:2]
    if bad == "client":
        b["client_order_id"] = a["client_order_id"]
    if bad == "duplicate":
        b["broker_id"] = a["broker_id"]
    if bad == "decrease":
        a["history"][0][2] = 6
    if bad == "naive":
        a["sent"] = a["sent"][:-6]
    if bad == "negative":
        a["qty"] = -1
    if bad == "invalid":
        a["history"][-1][3] = "NaN"
    with pytest.raises(EvidenceError):
        normalize(book)


def test_change_mid_copy(sample, monkeypatch):
    state, root, snap = sample
    source = bundle.sweeps

    def changed(path, day):
        yield from source(path, day)
        path.write_text("")

    monkeypatch.setattr(bundle, "sweeps", changed)
    with pytest.raises(EvidenceError, match="source_changed"):
        bundle.export(state, root, DAY, snap)
    assert not list((root / DAY).iterdir())


def test_unresolved_and_pnl(sample):
    state, root, snap = sample
    book = read_book(state, DAY)
    book["orders"].pop()
    book["portfolio"] = ledger(book["orders"])
    book["portfolio"]["realized"] = "4"
    save(state / f"paper-w2/{DAY}.json", book)
    snap["open"] = [True]
    r = bundle.export(state, root, DAY, snap)
    assert {"not_flat", "pnl_mismatch", "broker_mismatch", "broker_exposure"} <= set(
        r["issues"]
    )
    assert r["reserved_slots"] == 1


@pytest.mark.parametrize("change", ["quantity", "account", "price", "duplicate"])
def test_broker_disagreement(sample, change):
    state, root, snap = sample
    if change == "quantity":
        snap["orders"][0]["filled_qty"] = "4"
    if change == "price":
        snap["orders"][0]["filled_avg_price"] = "10.11"
    if change == "account":
        snap["account"] = "other"
    if change == "duplicate":
        snap["orders"][1] = snap["orders"][0]
    assert "broker_mismatch" in bundle.export(state, root, DAY, snap)["issues"]


def test_empty_session(sample):
    state, root, snap = sample
    book = read_book(state, DAY)
    save(state / f"paper-w2/{DAY}.json", dict(book, orders=[], portfolio=ledger([])))
    snap["orders"] = []
    r = bundle.export(state, root, DAY, snap)
    assert r["attempts"] == 0 and r["restore_passed"] and r["broker_orders_match"]


def test_private_reader(sample):
    _, _, snap = sample
    seen = []

    def mock(req):
        assert req.method == "GET" and str(req.url).startswith(reader.PAPER + "/v2/")
        seen.append(req.url.path)
        response = []
        if req.url.path == "/v2/account":
            response = {"id": "sensitive-account"}
        if req.url.params.get("status") == "all":
            assert req.url.params["after"] == at("00:00:00")
            assert req.url.params["until"] == at("00:00:00").replace(DAY, DAYS[1])
            response = snap["orders"]
        return httpx.Response(200, json=response)

    env = {
        "ALPACA_API_KEY": "PKfixture",
        "ALPACA_SECRET_KEY": "sensitive",
        "BROKER": "alpaca",
        "LIVE_TRADING_ENABLED": "false",
    }
    transport = httpx.MockTransport(mock)
    data = reader.snapshot(env, DAY, transport)
    assert data["account"] == IDENTITY and len(data["orders"]) == 4
    assert seen == ["/v2/account", "/v2/orders", "/v2/positions", "/v2/orders"]
    with pytest.raises(EvidenceError):
        reader.snapshot(dict(env, LIVE_TRADING_ENABLED="true"), DAY, transport)
    with pytest.raises(EvidenceError):
        reader.snapshot(
            dict(env, ALPACA_BASE_URL="https://example.com"), DAY, transport
        )
    assert len(seen) == 4


def test_full_roster_and_redacted_evidence(sample):
    state, root, snap = sample
    save(state / "universe.json", {"date": DAY, "symbols": ["ABC", "ACMEpA"]})
    save(state / "trader.json", {"at": at("13:00:00"), "phase": "sensitive"})
    receipt = bundle.export(state, root, DAY, snap)
    assert receipt["broker_orders_net_zero"] and receipt["broker_orders_match"]
    assert "sensitive" not in (root / DAY / "1/coverage.json").read_text()
    p = root / DAY / "1.receipt.json"
    assert json.loads(p.read_text())["sha256"] == receipt["sha256"]
    p.write_text("{}")
    with pytest.raises(EvidenceError, match="receipt_mismatch"):
        bundle.export(state, root, DAY, snap)


def test_snapshot_limit_and_timing(sample):
    state, root, snap = sample
    with pytest.raises(EvidenceError, match="premature_snapshot"):
        bundle.export(state, root, DAY, dict(snap, at=at("10:40:00")))
    with pytest.raises(EvidenceError, match="truncated_snapshot"):
        bundle.export(state, root, DAY, dict(snap, orders=snap["orders"] * 125))


def test_risk_and_time_evidence(sample):
    state, root, snap = sample
    book = read_book(state, DAY)
    book["orders"][0]["quote"].update(limit="150", quote_at=at("09:38:00"))
    save(state / f"paper-w2/{DAY}.json", book)
    receipt = bundle.export(state, root, DAY, snap)
    assert receipt["stale_at_submission"] == 1
    assert receipt["exit_submissions_over_30m"] == 2
    assert "limit_violation" in receipt["issues"]


def test_cli_limits_output(sample, monkeypatch, capsys):
    import io

    from scripts import w2_handoff as cli

    state, root, snap = sample
    monkeypatch.setattr(cli, "STATE", state)
    monkeypatch.setattr(cli, "ROOT", root)
    monkeypatch.setattr(cli, "inventory", dict)
    monkeypatch.setattr(cli.sys, "argv", ["handoff", DAY])
    monkeypatch.setattr(cli.sys, "stdin", io.StringIO(json.dumps(snap)))
    assert cli.main() == 0
    out = capsys.readouterr().out
    assert json.loads(out)["decision"] == "HOLD"
    assert "sensitive" not in out and "ABC" not in out and IDENTITY not in out
