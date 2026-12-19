"""Private, immutable handoff revisions and offline SQLite restore."""

import json
import os
import re
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from .w2_handoff import (
    DAYS,
    ET,
    comparison,
    count,
    fingerprint,
    normalize,
    number,
    read_book,
    replay,
    require,
    sweeps,
    symbol,
    utc,
)

TEMPLATE = (
    Path(__file__).resolve().parents[2]
    / "evaluation/shadow_rollout/session_manifest.template.json"
)
FILES = (
    "w2-orders.jsonl",
    "broker-reconciliation.json",
    "sweeps.jsonl",
    "coverage.json",
    "health.json",
)


def encode(row):
    return json.dumps(row, sort_keys=True, separators=(",", ":"), allow_nan=False)


def component(folder, name, rows, status):
    path = folder / name
    n = 0
    with path.open("x") as out:
        for n, row in enumerate(rows, 1):
            out.write(encode(row) + "\n")
    return {
        "file": name,
        "rows": n,
        "bytes": path.stat().st_size,
        "sha256": fingerprint(path),
        "status": status if n else "missing",
    }


def source_state(state, day):
    """Detect replacement or append during collection, including rollover."""
    paths = [
        "paper-w2/ledger.json",
        f"paper-w2/{day}.json",
        f"{day}.scans.jsonl",
        "scan.json",
        "trader.json",
        "sweep.json",
        "universe.json",
        "v1/capture.json",
        f"v1/{day}.chain.json",
    ]
    result = {}
    for name in paths:
        path = state / name
        require(not path.is_symlink() and not path.parent.is_symlink(), "linked_input")
        if path.exists():
            st = path.stat()
            result[name] = st.st_ino, st.st_mtime_ns, st.st_size
    return result


def context(state, day):
    result = {}
    for name in (
        "universe",
        "scan",
        "trader",
        "sweep",
        "v1/capture",
        f"v1/{day}.chain",
    ):
        path = state / (name + ".json")
        result[name] = None
        if not path.exists():
            continue
        row = json.loads(path.read_bytes())
        if name == "universe":
            if row["date"] == day:
                result[name] = {"symbols": [symbol(s) for s in row["symbols"]]}
            continue
        at = utc(row["at"])
        if str(datetime.fromisoformat(at).astimezone(ET).date()) != day:
            continue
        item = {"at": at}
        if name in ("scan", "sweep"):
            item.update(
                {
                    k: count(row[k])
                    for k in ("requested", "received", "eligible")
                    if k in row
                }
            )
            item["complete"] = row.get("phase") == "complete"
        elif name == "trader":
            item["flat_reported"] = row.get("phase") in ("flat", "daily limit")
        elif name.endswith(".chain"):
            item.update(usable=count(row["usable"]), opra=row["feed"] == "opra")
        else:
            item["denied"] = "403" in row["message"]
        result[name] = item
    return result


def build(folder, state, day, snapshot, services, revision, previous):
    before = source_state(state, day)
    book = read_book(state, day)
    orders = normalize(book)
    saved = book["portfolio"]
    portfolio = {
        "realized": str(number(saved["realized"])),
        "attempts": count(saved["attempts"]),
        "slots": count(saved["slots"]),
        "positions": {
            symbol(s): count(p["qty"]) for s, p in saved["positions"].items()
        },
    }
    totals, issues = replay(orders, portfolio)
    report = comparison(book, snapshot)
    if report["orders_match"] is None:
        issues.append("broker_missing")
    elif not report["orders_match"]:
        issues.append("broker_mismatch")
    if report.get("broker_orders_net_zero") is False:
        issues.append("broker_orders_not_flat")
    if report["flat_now"] is False:
        issues.append("broker_exposure")
    if report["close_snapshot"] is None:
        issues.append("no_same_day_close_snapshot")
    meta = context(state, day)
    versions = {k: services.get(k) for k in ("exporter", "runner", "scanner", "board")}
    require(
        all(v is None or re.fullmatch("[a-f0-9]{40}", v) for v in versions.values()),
        "invalid_version",
    )
    health = {
        "current_commits": versions,
        "historical_service_metrics": None,
        "clock_synced_now": services.get("clock_synced") is True,
        "persistent_journal_directory": services.get("journal") is True,
    }
    coverage = {
        "portfolio": portfolio,
        "rolling": meta,
        "fees": None,
        "pre_filter_capture": False,
    }
    files = [
        component(folder, FILES[0], orders, "partial" if issues else "verified"),
        component(
            folder,
            FILES[1],
            [report],
            {True: "verified", False: "failed", None: "missing"}[
                report["orders_match"]
            ],
        ),
        component(
            folder, FILES[2], sweeps(state / f"{day}.scans.jsonl", day), "partial"
        ),
        component(folder, FILES[3], [coverage], "partial"),
        component(folder, FILES[4], [health], "partial"),
    ]
    require(before == source_state(state, day), "source_changed")
    if not files[2]["rows"]:
        issues.append("no_sweeps")
    manifest = json.loads(TEMPLATE.read_bytes())
    manifest.update(
        state="sealed",
        session_date_et=day,
        session_type="W2_paper_execution",
        captured_at_utc=datetime.now(UTC).isoformat(),
        revision=revision,
        supersedes_sha256=previous,
        feeds=["iex"],
        strategy_versions={"W2": "paper"},
        components=files,
        w2=totals,
        exceptions=issues,
    )
    manifest["source_commits"]["exporter"] = versions["exporter"]
    manifest["verification"].update(
        redaction_passed=True,
        broker_matched=report["orders_match"],
        market_replay_supported=False,
        execution_replay_supported=True,
    )
    manifest["review"].update(decision="HOLD", next_action="private_review")
    (folder / "manifest.json").write_text(encode(manifest) + "\n")


def load_verified(folder, expected):
    """Verify the external digest before interpreting any manifest fields."""
    require(
        not folder.is_symlink()
        and {p.name for p in folder.iterdir()} == {*FILES, "manifest.json"}
        and all(not p.is_symlink() for p in folder.iterdir()),
        "unexpected_contents",
    )
    manifest = folder / "manifest.json"
    require(fingerprint(manifest) == expected, "manifest_digest")
    m = json.loads(manifest.read_bytes())
    require(
        m["schema_version"] == 1
        and m["state"] == "sealed"
        and m["session_date_et"] in DAYS
        and [part["file"] for part in m["components"]] == list(FILES),
        "manifest_schema",
    )
    for item in m["components"]:
        path = folder / item["file"]
        require(
            path.stat().st_size == item["bytes"]
            and fingerprint(path) == item["sha256"],
            "component_digest",
        )
        with path.open() as stream:
            require(sum(1 for _ in stream) == item["rows"], "row_count")
    orders = [json.loads(line) for line in (folder / FILES[0]).read_text().splitlines()]
    portfolio = json.loads((folder / FILES[3]).read_bytes())["portfolio"]
    totals, _ = replay(orders, portfolio)
    require(totals == m["w2"], "replay_mismatch")
    return m, orders, portfolio


def restore(folder, expected, db):
    m, orders, portfolio = load_verified(folder, expected)
    key = (m["session_date_et"], m["revision"])
    with db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS sessions(day,rev,digest,totals,PRIMARY KEY(day,rev))"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS intents(day,rev,seq,payload,PRIMARY KEY(day,rev,seq))"
        )
        prior = db.execute(
            "SELECT digest,totals FROM sessions WHERE day=? AND rev=?", key
        ).fetchone()
        if prior:
            require(prior == (expected, encode(m["w2"])), "revision_conflict")
        else:
            db.execute(
                "INSERT INTO sessions VALUES(?,?,?,?)",
                (*key, expected, encode(m["w2"])),
            )
            db.executemany(
                "INSERT INTO intents VALUES(?,?,?,?)",
                ((*key, i, encode(o)) for i, o in enumerate(orders)),
            )
        restored = [
            json.loads(r[0])
            for r in db.execute(
                "SELECT payload FROM intents WHERE day=? AND rev=? ORDER BY seq", key
            )
        ]
        require(
            restored == orders and replay(restored, portfolio)[0] == m["w2"],
            "restore_failed",
        )
    return 0 if prior else len(orders)


def verify(folder, expected):
    m, orders, _ = load_verified(folder, expected)
    with TemporaryDirectory(dir=folder.parent) as root:
        db = sqlite3.connect(str(Path(root) / "restore.sqlite"))
        try:
            require(restore(folder, expected, db) == len(orders), "initial_restore")
            changes = db.total_changes
            require(
                restore(folder, expected, db) == 0 and db.total_changes == changes,
                "repeat_restore",
            )
        finally:
            db.close()
    report = json.loads((folder / FILES[1]).read_bytes())
    zero = [o["status"] for o in orders if o["side"] == "buy" and o["filled"] == "0"]
    health = json.loads((folder / FILES[4]).read_bytes())
    return dict(
        day=m["session_date_et"],
        clock_synced_at_export=health["clock_synced_now"],
        journal_directory=health["persistent_journal_directory"],
        broker_orders_net_zero=report.get("broker_orders_net_zero"),
        revision=m["revision"],
        sha256=expected,
        **m["w2"],
        zero_fill_statuses=zero,
        broker_orders_match=report["orders_match"],
        flat_at_snapshot=report["flat_now"],
        same_day_flat=report["close_snapshot"],
        restore_passed=True,
        digests_passed=True,
        second_import_changes=0,
        market_replay=False,
        issues=m["exceptions"],
        decision="HOLD",
    )


def export(state, root, day, snapshot=None, services=None, revision=1):
    require(day in DAYS and type(revision) is int and revision > 0, "invalid_session")
    require(
        not root.is_symlink() and not root.resolve().is_relative_to(state.resolve()),
        "unsafe_destination",
    )
    root.mkdir(mode=0o700, exist_ok=True)
    parent = root / day
    parent.mkdir(mode=0o700, exist_ok=True)
    for path in (root, parent):
        require(
            not path.is_symlink()
            and path.stat().st_uid == os.geteuid()
            and not path.stat().st_mode & 0o077,
            "private_directory_required",
        )
    target = parent / str(revision)
    anchor = parent / f"{revision}.sha256"
    previous = None
    if revision > 1:
        previous = (parent / f"{revision - 1}.sha256").read_text().strip()
        load_verified(parent / str(revision - 1), previous)
    if (
        target.exists()
        or anchor.exists()
        or (parent / f"{revision}.receipt.json").exists()
    ):
        require(
            target.is_dir() and anchor.is_file() and not anchor.is_symlink(),
            "partial_revision",
        )
        receipt = verify(target, anchor.read_text().strip())
        recorded = parent / f"{revision}.receipt.json"
        require(
            recorded.is_file()
            and not recorded.is_symlink()
            and json.loads(recorded.read_bytes()) == receipt,
            "receipt_mismatch",
        )
        require(
            receipt["day"] == day and receipt["revision"] == revision,
            "revision_conflict",
        )
        return dict(receipt, cached=True)
    with TemporaryDirectory(dir=parent) as staging:
        folder = Path(staging) / "bundle"
        folder.mkdir(mode=0o700)
        build(folder, state, day, snapshot, services or {}, revision, previous)
        digest = fingerprint(folder / "manifest.json")
        receipt = verify(folder, digest)
        folder.rename(target)
        with (parent / f"{revision}.receipt.json").open("x") as stream:
            stream.write(encode(receipt) + "\n")
        with anchor.open("x") as stream:
            stream.write(digest + "\n")
    return dict(receipt, cached=False)
