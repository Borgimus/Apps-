#!/usr/bin/env bash
# Pin only the W2 execution service to the new checkout. Never submit an order.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
root=$PWD
state=/root/trader-lab
old=/root/trader-lab-bac1918cc29bb10345ea6067308c65941f9464aa
units=/etc/systemd/system
unit=trader-lab-run.service
timer=trader-lab-run.timer
fail() { echo "Alert upgrade stopped: $*" >&2; exit 1; }
[[ $EUID == 0 && -d "$state" && ! -L "$state" ]] || fail 'expected the existing W2 installation'
exec 9>"$state/install.lock"
flock -n 9 || fail 'installation already running'
clean() {
    local sha changes
    sha=$(git -C "$1" rev-parse HEAD) || return 1
    changes=$(git -C "$1" status --porcelain) || return 1
    [[ "$1" == "/root/trader-lab-$sha" && -z "$changes" ]]
}
clean "$root" || fail 'unexpected or modified checkout'
current=$(cat "$state/release")
if [[ "$current" == "$root" ]]; then
    echo 'W2 close alerts already installed. No changes.'
    exit 0
fi
[[ "$current" == "$old" && -f "$state/paper-w2/ledger.json" ]] || fail 'unexpected W2 version or missing ledger'
clean "$old" || fail 'original W2 checkout changed'
[[ ! -e "$state/KILL_SWITCH" && ! -e "$old/KILL_SWITCH" && ! -e "$root/KILL_SWITCH" ]] || fail 'paper stop active'
between_sessions() {
    # W2 stops entries at 11:45 and requests all remaining exits at 12:15.
    # The flat-account and idle-runner checks below still have to pass.
    local hhmm
    hhmm=$(TZ=America/New_York date +%H%M)
    [[ $hhmm =~ ^[0-9]{4}$ ]] || fail 'invalid Eastern clock'
    (( 10#$hhmm >= 1215 || 10#$hhmm < 900 )) || fail 'run from 12:15 PM until before 9 AM Eastern'
}
between_sessions
systemctl is-active --quiet "$timer" || fail 'paper timer disabled'
systemctl is-active --quiet "$unit" && fail 'paper runner busy'
# Existing checks require matching keys, empty broker positions and orders,
# a reconciled W2 journal, paper-only credentials and a disarmed legacy runner.
bash "$old/scripts/ops/lab.sh" check | grep -F 'W2 checked' | grep -F 'Paper enabled=True' || fail 'W2 must be enabled, reconciled and flat'
save=$(mktemp -d "$state/before-alerts.XXXXXX")
mkdir "$save/before" "$save/after"
bash "$old/scripts/ops/install_lab.sh" --render "$save/before"
bash scripts/ops/install_lab.sh --render "$save/after"
cmp -s "$save/before/$unit" "$units/$unit" || fail 'customized runner'
cmp -s "$save/before/$timer" "$units/$timer" || fail 'customized timer'
systemd-analyze verify "$save/after/$unit"
cp -p "$state"/{release,paper-enabled.json} "$save/"
cp -p "$state/paper-w2/ledger.json" "$save/"
echo "W2 backup: $save"
rollback() {
    trap - EXIT
    echo "Restoring previous W2 runner from $save" >&2
    install -m 0644 "$save/before/$unit" "$units/"
    cp -p "$save"/{release,paper-enabled.json} "$state/"
    systemctl daemon-reload
    systemctl start "$timer"
    exit 1
}
between_sessions
trap rollback EXIT
systemctl stop "$timer"
if systemctl is-active --quiet "$unit"; then fail 'paper runner busy'; fi
install -m 0644 "$save/after/$unit" "$units/"
systemctl daemon-reload
# Repeat the broker and ledger checks under the execution lock, then pin the
# existing paper authorization to this commit. No change to the W2 book.
bash scripts/ops/lab.sh enable-paper | grep -F 'W2 checked' | grep -F 'Paper enabled=True'
printf '%s\n' "$root" > "$state/release"
systemctl start "$timer"
systemctl is-active --quiet "$timer"
trap - EXIT
echo 'W2 close P&L alerts installed. Paper timer active.'
