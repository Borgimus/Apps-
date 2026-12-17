"""Private W1 runtime. Scanner and execution run in separate resource groups."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

import httpx

from app.operations.monitor import notify, write_json
from app.stock_paper.market import Client, now_et, stamp, sweep, market_open
from app.stock_paper.engine import Engine, capacity, require_flat

ROOT = Path(__file__).resolve().parents[1]
STATE = Path("/root/trader-lab")
OLD = Path("/root/trader-release")
LEGACY_ARM = Path("/root/.session_armed")
ARM = STATE / "paper-enabled.json"


def identity():
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    return dict(
        cohort="W1",
        release=commit,
        key=hashlib.sha256(os.environ["ALPACA_API_KEY"].encode()).hexdigest(),
    )


def allowed(signature):
    return (
        ARM.is_file()
        and not ARM.is_symlink()
        and not (STATE / "KILL_SWITCH").exists()
        and not (ROOT / "KILL_SWITCH").exists()
        and (OLD / "KILL_SWITCH").is_file()
        and not LEGACY_ARM.exists()
        and valid_marker(signature)
    )


def valid_marker(signature):
    try:
        return json.loads(ARM.read_text()) == signature
    except (ValueError, OSError):
        return False


def check(api, signature, enable):
    account = api.get("account")
    if capacity(account) < 5:
        raise ValueError("Insufficient paper cash")
    require_flat(api)
    roster = api.assets()
    if "SPY" not in roster:
        raise ValueError("Incomplete asset master")
    api.snapshots(["SPY"])
    if not (OLD / "KILL_SWITCH").is_file() or LEGACY_ARM.exists():
        raise ValueError("Legacy observer is not disarmed")
    journal = STATE / "paper/ledger.json"
    if journal.exists():
        from app.stock_paper.engine import account_id, ledger, FINAL

        saved = json.loads(journal.read_text())
        if (
            saved["account"] != account_id(account)
            or ledger(saved["orders"])["qty"]
            or any(o["status"] not in FINAL for o in saved["orders"])
        ):
            raise ValueError("Unreconciled local ledger")
    else:
        previous = api.get(
            "orders",
            status="all",
            limit=500,
            after=now_et()
            .replace(hour=0, minute=0, second=0, microsecond=0)
            .isoformat(),
        )
        if not isinstance(previous, list) or previous:
            raise ValueError(
                "No local journal and paper orders today. Reconcile before setup"
            )
    if enable:
        from app.stock_paper.engine import account_id

        if not journal.exists():
            write_json(
                journal,
                dict(
                    date=str(now_et().date()),
                    account=account_id(account),
                    cohort="W1",
                    orders=[],
                ),
            )
        if (STATE / "KILL_SWITCH").exists() or (ROOT / "KILL_SWITCH").exists():
            raise ValueError("Paper stop active")
        write_json(ARM, signature)
    print(
        f"W1 checked {len(roster)} active tradable US equities. Paper enabled={allowed(signature)}"
    )


def status(name, **fields):
    write_json(STATE / (name + ".json"), dict(at=now_et().isoformat(), **fields))


def scan(api):
    if not market_open(api.get("clock"), now_et()):
        status("scan", phase="market closed")
        return
    path = STATE / "universe.json"
    day = str(now_et().date())
    roster = json.loads(path.read_text()) if path.exists() else {}
    if roster.get("date") != day:
        roster = dict(date=day, symbols=api.assets())
        write_json(path, roster)

    def progress(values):
        status("scan", phase="running", **values)

    rows = sweep(api, roster["symbols"], progress=progress)
    current = json.loads((STATE / "scan.json").read_text())
    current.update(at=now_et().isoformat(), phase="complete", picks=rows)
    write_json(STATE / "sweep.json", current)
    write_json(STATE / "scan.json", {k: v for k, v in current.items() if k != "picks"})
    with (STATE / f"{day}.scans.jsonl").open("a") as stream:
        stream.write(json.dumps(current) + "\n")


def run(api, signature):
    def alert(message):
        print(message, flush=True)
        order = engine.orders[-1]
        code = f"paper_{len(engine.orders)}_{order['status']}_{order['filled']}"
        notify(STATE, code, message)

    engine = Engine(api, STATE / "paper", lambda: allowed(signature), alert=alert)
    if not engine.book and not ARM.exists():
        status("trader", phase="disabled", enabled=False)
        return
    while True:
        path = STATE / "sweep.json"
        picks = []
        if (
            engine.entry_window(now_et())
            and path.exists()
            and not engine.book.get("position", {}).get("qty")
            and (
                not engine.orders
                or engine.orders[-1]["status"]
                in {"filled", "expired", "canceled", "rejected"}
            )
        ):
            scan_status = json.loads((STATE / "scan.json").read_text())
            data = json.loads(path.read_text())
            if (
                scan_status["phase"] in {"running", "complete"}
                and data["phase"] == "complete"
                and data["requested"] == data["universe"]
                and 0 <= (now_et() - stamp(data["at"])).total_seconds() <= 150
            ):
                picks = data["picks"]
        phase = engine.tick(picks)
        status("trader", phase=phase, enabled=allowed(signature), **engine.mark)
        if phase in {"flat", "daily limit", "scanning"}:
            return
        time.sleep(3)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["check", "enable-paper", "scan", "run"])
    task = parser.parse_args().command
    STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with (STATE / ("scan.lock" if task == "scan" else "execution.lock")).open(
        "a"
    ) as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        api = Client(os.environ)
        try:
            if task in {"check", "enable-paper"}:
                check(api, identity(), task == "enable-paper")
            elif task == "scan":
                scan(api)
            else:
                run(api, identity())
        except Exception as exc:
            detail = type(exc).__name__
            if isinstance(exc, httpx.HTTPStatusError):
                detail += f" HTTP {exc.response.status_code}"
            if isinstance(exc, ValueError) and str(exc) in {
                "Incomplete asset master",
                "Unreconciled local ledger",
                "Paper account must be flat with no working orders",
                "Insufficient paper cash",
                "Legacy observer is not disarmed",
                "Paper stop active",
                "Paper position mismatch",
                "Paper account changed",
                "Unmanaged paper exposure",
                "Unrecognized working orders",
                "No local journal and paper orders today. Reconcile before setup",
                "Incomplete or malformed equity list",
                "Paper account blocked",
            }:
                detail = str(exc)
            message = f"W1 {task} failed ({detail}). Check paper account, orders and service journal."
            status("scan" if task == "scan" else "trader", phase=message, enabled=False)
            notify(STATE, "paper_fault_" + task.replace("-", "_"), message)
            raise SystemExit(message) from None
        finally:
            api.http.close()


if __name__ == "__main__":
    main()
