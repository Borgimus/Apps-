#!/usr/bin/env bash
# Move a flat and enabled W1 installation to the W2 checkout between sessions.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
root=$PWD
state=/root/trader-lab
old=/root/trader-lab-34cf006742abfb8057126af19ce244f8b8e0009d
units=/etc/systemd/system
py=/root/trader-release/.venv/bin/python
fail() { echo "Upgrade stopped: $*" >&2; exit 1; }
[[ $EUID == 0 && "$root" == "/root/trader-lab-$(git rev-parse HEAD)" ]] || fail 'unexpected checkout'
[[ -z "$(git status --porcelain)" ]] || fail 'new checkout has local changes'
[[ -d $state && ! -L $state ]] || fail 'missing lab'
exec 9>"$state/install.lock"
flock -n 9 || fail 'installation already running'
if [[ $(cat "$state/release") == "$root" ]]; then
    echo 'W2 already installed. No changes.'
    systemctl is-active trader-lab-run.timer trader-lab-board.service
    exit
fi
[[ $(cat "$state/release") == "$old" && -f "$state/paper/ledger.json" ]] || fail 'unexpected W1 version or missing journal'
[[ ! -e "$state/KILL_SWITCH" && ! -e "$root/KILL_SWITCH" ]] || fail 'paper stop is active'
hour=$(TZ=America/New_York date +%H)
(( 10#$hour < 9 || 10#$hour >= 16 )) || fail 'run after 4 PM or before 9 AM Eastern'
systemctl is-active --quiet trader-lab-run.timer || fail 'W1 timer disabled'
[[ -z "$(git -C "$old" status --porcelain)" && "$old" == "/root/trader-lab-$(git -C "$old" rev-parse HEAD)" ]] || fail 'W1 checkout changed'
bash "$old/scripts/ops/lab.sh" check | grep -F 'Paper enabled=True' || fail 'W1 account, ledger or arming check failed'
bash scripts/ops/lab.sh check
ip=$(tailscale ip -4)
[[ "$ip" == 100.* ]] || fail 'missing Tailscale address'
export OPENBLAS_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
"$py" -c 'from pathlib import Path; from app.research.baseline import frozen_baseline; print(frozen_baseline(Path("."))["baseline_sha256"])'
save=$(mktemp -d "$state/w1-backup.XXXXXX")
mkdir "$save/before" "$save/after"
bash "$old/scripts/ops/install_lab.sh" --render "$save/before"
bash scripts/ops/install_lab.sh --render "$save/after"
systemd-analyze verify "$save/after"/*
for f in "$save/before"/*; do
    cmp -s "$f" "$units/${f##*/}" || fail "customized unit ${f##*/}"
done
cp -p "$state"/{release,paper-enabled.json} "$save/"
cp -p "$state/paper/ledger.json" "$save/"
rollback(){
    trap - EXIT
    echo "Restoring W1 from $save" >&2
    set +e
    install -m 0644 "$save/before"/trader-lab-{board,run,scan}.service "$units/"
    cp -p "$save"/{release,paper-enabled.json} "$state/"
    systemctl daemon-reload
    systemctl restart trader-lab-board.service
    systemctl start trader-lab-run.timer
    exit 1
}
trap rollback EXIT
systemctl stop trader-lab-run.timer
if systemctl is-active --quiet trader-lab-run.service; then fail 'W1 runner busy'; fi
install -m 0644 "$save/after"/trader-lab-{board,run,scan}.service "$units/"
systemctl daemon-reload
systemctl restart trader-lab-board.service
curl -fsS --retry 8 --retry-connrefused --retry-delay 1 --noproxy '*' "http://$ip:8787/status" |
    "$py" -c 'import json,sys; d=json.load(sys.stdin); sys.exit(0 if (d["cohort"], d["max_slots"], d["max_attempts"]) == ("W2",10,30) else 1)'
bash scripts/ops/lab.sh enable-paper | grep -F 'Paper enabled=True'
printf '%s\n' "$root" > "$state/release"
systemctl start trader-lab-run.timer
systemctl is-active --quiet trader-lab-run.timer
trap - EXIT
systemctl start --no-block trader-lab-run.service
echo "W2 active. 10 positions, 30 entry attempts. http://$ip:8787/"
