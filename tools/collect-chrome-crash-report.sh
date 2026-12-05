#!/usr/bin/env bash
# Read-only tab crash evidence; no profile changes or browser restarts.
set -u
umask 077
if [ "$(id -u)" -eq 0 ]; then
    echo 'Run as your desktop user, without sudo.' >&2
    exit 1
fi
since="${1:-2 hours ago}"
until="${2:-now}"
report=$(mktemp "$HOME/devos-chrome-crash-$(date +%Y%m%d-%H%M%S)-XXXXXXXX.txt") || exit 1
priv=()
if command -v sudo >/dev/null && sudo -v; then priv=(sudo -n); fi
capture() {
    local label="$1"
    shift
    printf '\n===== %s =====\n' "$label"
    timeout 20 "$@" 2>&1
    local status=$?
    if [ "$status" -ne 0 ]; then printf '[unavailable or failed: %s]\n' "$status"; fi
}
{
    printf 'DevOS Chrome tab crash report\nWindow: %s through %s (PC local time)\n' "$since" "$until"
    capture 'Time' timedatectl
    capture 'Chrome version' google-chrome --version
    capture 'Installed browser and graphics packages' dpkg-query -W google-chrome-stable libgl1-mesa-dri mesa-vulkan-drivers
    capture 'Kernel' uname -a
    capture 'CPU capabilities' lscpu
    capture 'Graphics drivers' lspci -nnk
    capture 'Memory and swap now (not historical)' sh -c 'free -h; swapon --show; cat /proc/pressure/memory'
    capture 'Shared memory and disk space' df -h /dev/shm /tmp "$HOME"
    capture 'Kernel crash, GPU and OOM evidence' "${priv[@]}" journalctl _TRANSPORT=kernel --since "$since" --until "$until" --case-sensitive=no --grep='chrome|chromium|segfault|gpu|oom|out of memory|drm.*(reset|hang|fault)' -n 600 --no-pager -o short-iso
    capture 'OOM service evidence' "${priv[@]}" journalctl -u systemd-oomd -u earlyoom --since "$since" --until "$until" -n 200 --no-pager -o short-iso
    capture 'Crash metadata' "${priv[@]}" coredumpctl list --since "$since" --until "$until" --no-pager
    capture 'Coredump journal' "${priv[@]}" journalctl -t systemd-coredump --since "$since" --until "$until" -n 100 --no-pager -o short-iso
    capture 'Browser watcher errors' journalctl --user -u devos-browser-profiles.service --since "$since" --until "$until" -p warning -n 100 --no-pager
    capture 'Chrome processes (no page URLs)' ps -C chrome -o pid,ppid,stat,rss,comm,cgroup
    capture 'App memory limits' systemctl --user show app.slice background.slice -p MemoryHigh -p MemoryMax -p MemoryPeak -p ManagedOOMMemoryPressure
    capture 'Launcher fingerprints' sha256sum /usr/local/bin/devos-browser /opt/google/chrome/google-chrome
    capture 'Chrome crash file metadata and relevant policies' python3 - <<'PY'
import json
import os
from pathlib import Path
from datetime import datetime
import re
safe_flags = {b'--process-per-site', b'--disable-dev-shm-usage', b'--disable-gpu', b'--disable-extensions'}
print('Allowlisted launch switches on running Chrome browser processes:')
for path in Path('/proc').glob('[0-9]*/cmdline'):
    try:
        if path.stat().st_uid != os.getuid() or (path.parent / 'comm').read_text().strip() != 'chrome':
            continue
        args = path.read_bytes().split(b'\0')
    except OSError:
        continue
    if any(arg.startswith(b'--type=') for arg in args):
        continue
    selected = [arg.decode('ascii') for arg in args if arg in safe_flags or re.fullmatch(
        rb'--(?:renderer-process-limit=[0-9]{1,5}|ozone-platform(?:-hint)?=(?:x11|wayland|auto|headless))', arg)]
    print(path.parent.name, ' '.join(selected) or '(no matching overrides)')
root = Path(os.environ.get('XDG_CONFIG_HOME', str(Path.home()/'.config')))/'google-chrome'
crashes = root/'Crash Reports'
print('Crash directory exists:', crashes.is_dir())
files = []
if crashes.is_dir():
    for p in crashes.rglob('*'):
        try:
            if p.is_file():
                stat = p.stat()
                files.append((stat.st_mtime, str(p.relative_to(crashes)), stat.st_size))
        except OSError:
            pass
for stamp, name, size in sorted(files, reverse=True)[:40]:
    print(datetime.fromtimestamp(stamp).isoformat(), size, name)
state = Path(os.environ.get('XDG_STATE_HOME', str(Path.home()/'.local/state')))/'devos'
print('Recent private launcher failure logs:')
logs = []
for p in state.glob('chrome-launch-*.log'):
    try:
        logs.append((p.stat().st_mtime, p))
    except OSError:
        pass
for stamp, p in sorted(logs, reverse=True)[:5]:
    print(datetime.fromtimestamp(stamp).isoformat(), p)
    try:
        # Bound both bytes and lines when reading a long-running browser log.
        with p.open('rb') as handle:
            handle.seek(max(0, p.stat().st_size - 32768))
            print('\n'.join(handle.read().decode('utf-8', errors='replace').splitlines()[-80:]))
    except OSError:
        print('unreadable')
keys = {'HardwareAccelerationModeEnabled', 'TotalMemoryLimitMb', 'HighEfficiencyModeEnabled', 'MemorySaverModeSavings', 'MetricsReportingEnabled'}
for p in sorted(Path('/etc/opt/chrome/policies').glob('*/*.json')):
    try:
        data = json.loads(p.read_text())
        selected = {k: v for k, v in data.items() if k in keys}
        if selected:
            print(p, json.dumps(selected, sort_keys=True))
    except (OSError, ValueError):
        print(p.name, 'unreadable')
PY
} >"$report" 2>&1
printf '\nSaved: %s\nReview before sharing: it contains local paths and system logs.\nBrowsers were left open.\n' "$report"
