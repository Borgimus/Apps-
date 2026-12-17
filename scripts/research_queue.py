"""Run one isolated cache-only job per invocation. Never edit the source registry."""

import argparse
from datetime import datetime, time
import fcntl
import json
from pathlib import Path
import sys
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.operations.monitor import notify, retry_notifications, write_json

ET = ZoneInfo("America/New_York")
JOBS = ("A6", "A4", "S3", "S1")


def execute(job, folder, cache):
    from scripts.hypothesis import (
        historical_screen,
        intraday_source,
        rule_for,
        progress,
    )
    from app.hypotheses.registry import sha, verify_registration
    from app.research.baseline import frozen_baseline
    from app.research.history.bars import AlpacaHistory
    from app.research.replay.best_case import best_case
    from app.research.replay.report import save_report

    frozen_baseline(ROOT)
    registration = verify_registration(ROOT, job)
    if job.startswith("S"):
        expected = json.loads(
            (ROOT / f"evaluation/hypotheses/{job}/report.json").read_text()
        )
        rule = rule_for(ROOT, job)
        with AlpacaHistory(None, None, cache) as history:
            source = intraday_source(history, rule, "sip", scratch_dir=folder)
            report = best_case(source, rule, expected, progress=progress)
        best = report["best_case"]
        report.update(
            primary=best["primary"],
            checks=best["checks"],
            status="diagnostic_only",
            would_clear_historical_gates=best["status"] == "passed_phase1",
            reason="Hypothetical extremes only. Original screen remains blocked.",
        )
    else:
        report = historical_screen(ROOT, job, "sip", cache, scratch_dir=folder)
        report.update(phase="historical_screen")
    report.update(
        code_commit=sha(ROOT),
        preregistration_commit=registration,
        broker_entries_enabled=False,
    )
    save_report(folder, "report", report)
    return report


def run(folder, cache, worker=execute):
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        retry_notifications(folder, now=datetime.now(ET))
        for key in JOBS:
            state = folder / f"{key}.json"
            old = json.loads(state.read_text()) if state.exists() else {}
            if old.get("status") == "started":
                old.update(status="interrupted")
                write_json(state, old)
                notify(
                    folder,
                    f"interrupted_{key}_{old['attempt']}",
                    f"{key} stopped before completion. Review systemd journal.",
                )
            if old.get("complete") or old.get("attempt", 0) >= 2:
                continue
            num = old.get("attempt", 0) + 1
            out = folder / key / str(num)
            out.mkdir(parents=True, exist_ok=True)
            record = dict(
                id=key,
                attempt=num,
                status="started",
                started=datetime.now(ET).isoformat(),
            )
            write_json(state, record)
            print(f"Starting {key} attempt {num}", flush=True)
            try:
                report = worker(key, out, cache)
                if (
                    report["id"] != key
                    or report.get("broker_entries_enabled") is not False
                ):
                    raise ValueError("Invalid report identity")
                record.update(
                    complete=True,
                    status=report["status"],
                    primary=report["primary"],
                    passed=report.get("would_clear_historical_gates"),
                    report=str(out / "report.json"),
                )
                stat = record["primary"]
                message = f"{key} {record['status']} mean={stat['mean_bps']} bps t={stat['t']}"
                if record["passed"] is not None:
                    message += f" hypothetical pass={record['passed']}"
            except Exception as exc:
                record.update(status="error", error=type(exc).__name__)
                message = f"{key} attempt {num} failed ({type(exc).__name__}). Check SIP cache and journal."
                write_json(state, record)
                notify(folder, f"screen_{key}_{num}", message)
                raise
            write_json(state, record)
            print(json.dumps(record), flush=True)
            notify(folder, f"screen_{key}_{num}", message)
            return key


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    parser.add_argument("cache", type=Path)
    args = parser.parse_args()
    now = datetime.now(ET)
    if now.weekday() < 5 and time(6) <= now.time() < time(13, 30):
        sys.exit("Research queue paused during collection")
    run(args.folder, args.cache)
