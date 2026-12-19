"""Offline December pilot export and restore. Print only the aggregate receipt."""

import argparse
import json
import sqlite3
import subprocess
import sys
from decimal import DecimalException
from pathlib import Path

from app.research.w2_bundle import export
from app.research.w2_handoff import DAYS, EvidenceError

STATE = Path("/root/trader-lab")
ROOT = Path("/root/trader-w2-evidence")


def command(*args):
    try:
        return subprocess.check_output(
            args, stderr=subprocess.DEVNULL, text=True, timeout=5
        ).strip()
    except (OSError, subprocess.SubprocessError):
        return None


def inventory():
    result = {
        "exporter": command("git", "rev-parse", "HEAD"),
        "journal": Path("/var/log/journal").is_dir(),
        "clock_synced": command(
            "timedatectl", "show", "-p", "NTPSynchronized", "--value"
        )
        == "yes",
    }
    for role, name in (("runner", "run"), ("scanner", "scan"), ("board", "board")):
        path = command(
            "systemctl",
            "show",
            f"trader-lab-{name}.service",
            "-p",
            "WorkingDirectory",
            "--value",
        )
        result[role] = command("git", "-C", path, "rev-parse", "HEAD") if path else None
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("day", choices=DAYS)
    parser.add_argument("--revision", type=int, default=1)
    args = parser.parse_args()
    try:
        data = sys.stdin.read()
        snapshot = json.loads(data) if data else None
        receipt = export(STATE, ROOT, args.day, snapshot, inventory(), args.revision)
    except (
        OSError,
        sqlite3.Error,
        ValueError,
        KeyError,
        IndexError,
        TypeError,
        AttributeError,
        DecimalException,
        OverflowError,
    ) as exc:
        reason = str(exc) if isinstance(exc, EvidenceError) else type(exc).__name__
        print(json.dumps({"day": args.day, "decision": "HOLD", "error": reason}))
        return 1
    print(json.dumps(receipt))
    return int(bool(receipt["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
