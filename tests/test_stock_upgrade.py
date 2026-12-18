"""Exercise the upgrade in an isolated filesystem with no broker or systemd."""

import os
import subprocess
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    ("alerts", "case"),
    [
        (alerts, case)
        for alerts in (False, True)
        for case in ("success", "busy", "arming", "stopped", "session")
    ]
    + [
        (False, "dashboard"),
        (True, "exposure"),
        (True, "before_exit"),
        (True, "at_exit"),
        (True, "early"),
    ],
)
def test_upgrade(tmp_path, case, alerts):
    state = tmp_path / "trader-lab"
    old = tmp_path / "trader-lab-34cf006742abfb8057126af19ce244f8b8e0009d"
    if alerts:
        old = tmp_path / "trader-lab-bac1918cc29bb10345ea6067308c65941f9464aa"
    new = tmp_path / ("trader-lab-" + "f" * 40)
    units = tmp_path / "units"
    commands = tmp_path / "bin"
    units.mkdir()
    commands.mkdir()
    journal = state / ("paper-w2" if alerts else "paper") / "ledger.json"
    journal.parent.mkdir(parents=True)
    journal.write_text("unchanged")
    (state / "release").write_text(str(old))
    previous = "W2-original" if alerts else "W1"
    (state / "paper-enabled.json").write_text(previous)
    if case == "stopped":
        (state / "KILL_SWITCH").touch()
    for directory in (old, new):
        ops = directory / "scripts/ops"
        ops.mkdir(parents=True)
        (ops / "install_lab.sh").write_bytes(
            Path("scripts/ops/install_lab.sh").read_bytes()
        )
        (ops / "lab.sh").write_text("""
if [[ $1 == enable-paper ]]; then
    echo W2 > "$STATE/paper-enabled.json"
    if [[ $CASE == arming ]]; then exit 1; fi
fi
if [[ $CASE == exposure ]]; then exit 1; fi
echo 'W2 checked 13554 active tradable US equities. Paper enabled=True'
""")
    subprocess.run(
        ["bash", str(old / "scripts/ops/install_lab.sh"), "--render", str(units)],
        check=True,
    )
    filename = (
        "scripts/ops/upgrade_w2_alerts.sh" if alerts else "scripts/ops/upgrade_w2.sh"
    )
    upgrade = new / filename
    script = Path(filename).read_text()
    script = script.replace("/root/", str(tmp_path) + "/").replace(
        "/etc/systemd/system", str(units)
    )
    upgrade.write_text(script.replace("$EUID == 0", "1 == 1"))
    python = tmp_path / "trader-release/.venv/bin/python"
    python.parent.mkdir(parents=True)
    python.write_text(
        '#!/bin/bash\nif [[ "$2" == *frozen_baseline* ]]; then exit 0; fi\nexec "$TEST_PY" "$@"\n'
    )
    python.chmod(0o700)
    for name, body in {
        "git": 'if [[ $1 == -C ]]; then cd "$2"; shift 2; fi; if [[ $1 == rev-parse ]]; then echo "${PWD##*-}"; fi',
        "tailscale": "echo 100.64.0.1",
        "date": """
if [[ $1 == +%H ]]; then
    if [[ $CASE == session ]]; then echo 10; else echo 20; fi
else
    [[ $TZ == America/New_York && $1 == +%H%M ]] || exit 1
    case "$CASE" in
        session) echo 0900 ;;
        before_exit) echo 1214 ;;
        at_exit) echo 1215 ;;
        early) echo 0859 ;;
        *) echo 1235 ;;
    esac
fi
""",
        "systemd-analyze": "exit 0",
        "systemctl": """
echo "$@" >> "$STATE/actions"
if [[ $1 == is-active && $3 == trader-lab-run.service ]]; then
    [[ $CASE == busy ]]
fi
""",
        "curl": """if [[ $CASE == dashboard ]]; then exit 7; fi
echo '{"cohort":"W2","max_slots":10,"max_attempts":30}'""",
    }.items():
        command = commands / name
        command.write_text("#!/bin/bash\n" + body + "\n")
        command.chmod(0o700)
    env = dict(
        os.environ,
        CASE=case,
        STATE=str(state),
        TEST_PY=sys.executable,
        PATH=f"{commands}:/usr/bin:/bin",
    )
    result = subprocess.run(
        ["bash", str(upgrade)], env=env, capture_output=True, text=True, check=False
    )
    ok = case in ("success", "at_exit", "early")
    assert result.returncode == (0 if ok else 1), (result.stdout, result.stderr)
    assert (state / "release").read_text().strip() == str(new if ok else old)
    assert (state / "paper-enabled.json").read_text().strip() == (
        "W2" if ok else previous
    )
    assert journal.read_text() == "unchanged"
    for service in ("board", "scan", "run", "queue", "capture", "settle"):
        changed = ("run",) if alerts else ("board", "scan", "run")
        expected = new if ok and service in changed else old
        assert str(expected) in (units / f"trader-lab-{service}.service").read_text()
    if alerts and case in ("busy", "exposure"):
        assert "stop trader-lab-run.timer" not in (state / "actions").read_text()
    elif case in ("session", "stopped", "before_exit"):
        assert not (state / "actions").exists()
    else:
        actions = (state / "actions").read_text()
        assert "start trader-lab-run.timer" in actions
        assert ("start --no-block trader-lab-run.service" in actions) == (
            ok and not alerts
        )
