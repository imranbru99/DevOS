#!/usr/bin/env bash
# Read-only collection; no extension disabling, profile deletion or restart.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-chrome-incident.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/$revision/tools"
for file in diagnose-chrome-worker-log.py inspect-chrome-minidumps.py collect-chrome-crash-report.sh; do
    curl -fLsS "$base/$file" -o "$work/$file"
done
report="$HOME/devos-chrome-incident-$(date +%Y%m%d-%H%M%S).txt"
umask 077
{
    date -Is
    echo '===== Worker failures and extension names ====='
    /usr/bin/python3 "$work/diagnose-chrome-worker-log.py" "${@:2}"
    echo '===== Latest crash dump metadata ====='
    /usr/bin/python3 "$work/inspect-chrome-minidumps.py"
} | tee "$report"
bash "$work/collect-chrome-crash-report.sh" '3 hours ago' now
printf '\nIncident summary saved: %s\nNo browsers were closed or extensions changed. Review reports before sharing.\n' "$report"
