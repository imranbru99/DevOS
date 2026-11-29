#!/usr/bin/env bash
# Repair native Plasma display/suspend settings on an existing DevOS PC.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
seconds="${2:-3600}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
[[ "$seconds" =~ ^[0-9]+$ ]] || { echo 'Timeout must be seconds, or 0 for never.' >&2; exit 2; }
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
target=/usr/local/share/devos/components/power/power_settings.py
[ -f "$target" ] || { echo 'DevOS Power settings is not installed.' >&2; exit 1; }
work="$(mktemp -d /tmp/devos-power-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/$revision/components/power/power_settings.py" -o "$work/power_settings.py"
/usr/bin/python3 -m py_compile "$work/power_settings.py"
sudo install -m 0644 "$work/power_settings.py" "$target"
# Retire only the old DevOS idle daemon. Plasma now owns native idle detection;
# no browser, desktop, open power-settings window or unrelated process is killed.
/usr/bin/python3 - "$target" <<'PY'
import os
from pathlib import Path
import signal
import sys
target = sys.argv[1]
for proc in Path('/proc').iterdir():
    if not proc.name.isdigit():
        continue
    try:
        if proc.stat().st_uid != os.getuid():
            continue
        args = (proc/'cmdline').read_bytes().decode(errors='replace').split('\0')
        if target in args and '--daemon' in args:
            os.kill(int(proc.name), signal.SIGTERM)
            print('Stopped legacy DevOS idle daemon:', proc.name)
    except (OSError, ValueError):
        continue
PY
/usr/bin/python3 "$target" --screen-timeout "$seconds"
/usr/bin/python3 "$target" --sleep-timeout "$seconds"
/usr/bin/python3 "$target" --status
printf '\nApplied screen-off and system-sleep timeouts: %s seconds.\n' "$seconds"
printf 'Screen locking is separate; its security settings were preserved.\nReopen Power & sleep before changing these settings again.\n'
