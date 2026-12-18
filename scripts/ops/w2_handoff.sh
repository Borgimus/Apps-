#!/usr/bin/env bash
# No service changes or broker writes. Receipt and private archive only.
set -euo pipefail
umask 077
cd "$(dirname "$0")/../.."
py=/root/trader-release/.venv/bin/python
state=/root/trader-lab
out=/root/trader-w2-evidence
revision=${1:-1}
[[ $EUID == 0 && -x $py && -d $state/paper-w2 && ! -L $state && ! -L $out ]]
[[ $revision =~ ^[1-9][0-9]*$ && $# -le 1 ]]
[[ -z $(git status --porcelain) ]] || { echo 'Dirty checkout. Stopped.'; exit 1; }
clock=$(TZ=America/New_York date +%H%M)
if (( 10#$clock >= 900 && 10#$clock < 1215 )); then
    echo 'Run after 12:15 ET or before 09:00 ET.'
    exit 1
fi
mkdir -p -m 700 "$out"
[[ $(stat -c %u:%a "$out") == 0:700 ]]
exec 8<"$out"
flock -n 8 || { echo 'Handoff already running.'; exit 1; }
free_kb=$(df -Pk "$out" | awk 'END {print $4}')
(( free_kb > 2097152 )) || { echo 'HOLD. Less than 2 GiB disk reserve.'; exit 1; }
# The credentials exist only inside the paper reader subprocess.
paper_snapshot() (
    set -euo pipefail
    set -a
    source /root/trader-release/.env >/dev/null || exit 1
    source /root/trader-ops.env >/dev/null || exit 1
    set +a
    exec "$py" -B -m scripts.w2_paper_snapshot "$1"
)
status=0
for day in 2026-12-17 2026-12-18; do
    if [[ -e "$out/$day/$revision" ]]; then
        env -i PATH=/usr/bin:/bin "$py" -B -m scripts.w2_handoff "$day" --revision "$revision" </dev/null || status=1
    else
        paper_snapshot "$day" | env -i PATH=/usr/bin:/bin "$py" -B -m scripts.w2_handoff "$day" --revision "$revision" || status=1
    fi
done
if (( status )); then echo 'HOLD. Review receipt issues before advancing.'; fi
exit "$status"
