#!/usr/bin/env bash
# Install an immutable adjunct checkout. Never update trader-release or cron.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
root=$PWD
state=/root/trader-lab
old=/root/trader-release
mode=${1:-research}
[[ "$mode" == research || "$mode" == --paper || "$mode" == --render ]] || exit 2
if [[ "$mode" == --render ]]; then
    units=${2:?unit output directory}
else
    [[ $EUID == 0 && "$root" =~ ^/root/trader-lab-[0-9a-f]{40}$ ]]
    [[ "$root" == "/root/trader-lab-$(git rev-parse HEAD)" && -z "$(git status --porcelain)" ]]
    [[ -f "$old/KILL_SWITCH" && ! -e /root/.session_armed && -f /root/trader-ops.env ]]
    [[ ! -e "$root/KILL_SWITCH" && ! -e "$state/KILL_SWITCH" ]]
    [[ ! -L "$state" ]]
    mkdir -p "$state"
    exec 9>"$state/install.lock"
    flock -n 9
    if [[ -e "$state/release" && "$(cat "$state/release")" != "$root" ]]; then
        echo 'Existing installation detected. Preserve its ledger and review before upgrading.'
        exit 1
    fi
    if [[ "$mode" == research && -e "$state/paper-enabled.json" ]]; then
        echo 'Paper already configured. Use the separate stop command.'
        exit 1
    fi
    export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 PYTHONDONTWRITEBYTECODE=1
    "$old/.venv/bin/python" -c 'from app.research.baseline import frozen_baseline;from pathlib import Path; print(frozen_baseline(Path("."))["baseline_sha256"])'
    bash scripts/ops/lab.sh check
    ip=$(tailscale ip -4)
    [[ "$ip" == 100.* ]]
    units=$(mktemp -d)
    trap 'rm -rf "$units"' EXIT
fi
service(){
    local task=$1 max=$2 quota=$3 limit=$4 when=$5
    local name=trader-lab-$task
    cat > "$units/$name.service" <<EOF
[Unit]
Description=Trader lab $task
After=network-online.target tailscaled.service
Wants=network-online.target
[Service]
Type=simple
WorkingDirectory=$root
ExecStart=/bin/bash $root/scripts/ops/lab.sh $task
MemoryMax=$max
MemorySwapMax=0
CPUQuota=$quota
RuntimeMaxSec=$limit
Nice=10
UMask=0077
NoNewPrivileges=yes
PrivateTmp=yes
ProtectSystem=strict
ReadWritePaths=$state
EOF
    if [[ $task == board ]]; then
        printf 'Restart=always\nRestartSec=15s\n[Install]\nWantedBy=multi-user.target\n' >> "$units/$name.service"
    else
        if [[ $task == queue ]]; then
            printf 'MemoryHigh=240M\nNice=15\n' >> "$units/$name.service"
        fi
        cat > "$units/$name.timer" <<EOF
[Unit]
Description=Trigger Trader lab $task
[Timer]
OnCalendar=$when America/New_York
AccuracySec=1s
Persistent=false
[Install]
WantedBy=timers.target
EOF
    fi
}
service board 80M 20% infinity ''
service queue 288M 50% 75min '*-*-* 00..04,14..23:05,35:00'
service capture 225M 50% 100s 'Mon..Fri *-*-* 09:45:00'
service settle 225M 40% 25min 'Mon..Fri *-*-* 17:05:00'
service scan 160M 40% 5min 'Mon..Fri *-*-* 09..11:*:00'
service run 96M 40% 4h 'Mon..Fri *-*-* 09..15:*:05'
if [[ $mode == --render ]]; then exit 0; fi
systemd-analyze verify "$units"/*.service "$units"/*.timer
for file in "$units"/*; do
    dest=/etc/systemd/system/${file##*/}
    if [[ -e $dest && ! -e "$state/release" ]]; then echo "Unit already exists: $dest"; exit 1; fi
done
printf '%s\n' "$root" > "$state/release"
install -m 0644 "$units"/* /etc/systemd/system/
systemctl daemon-reload
systemctl enable --now trader-lab-board.service trader-lab-{queue,capture,settle,scan}.timer
curl --fail --retry 8 --retry-connrefused --retry-delay 1 --noproxy '*' -sS "http://$ip:8787/status" >/dev/null
if [[ $mode == --paper ]]; then
    systemctl enable --now trader-lab-run.timer
    bash scripts/ops/lab.sh enable-paper
    systemctl start --no-block trader-lab-run.service
fi
hour=$(TZ=America/New_York date +%H)
if (( 10#$hour >= 14 || 10#$hour < 5 )); then systemctl start --no-block trader-lab-queue.service; fi
echo "Private dashboard http://$ip:8787/"
echo "Stop entries and request an exit: touch /root/trader-lab/KILL_SWITCH"
