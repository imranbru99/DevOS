#!/usr/bin/env bash
# Read-only incident collection. Creates a private report in the user's state directory.
set -u
umask 077
if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    printf 'Usage: %s [SINCE [UNTIL]]\n' "${0##*/}"
    printf 'Example: %s "2026-12-05 22:30:00" "2026-12-05 22:45:00"\n' "${0##*/}"
    exit 0
fi
if [ "$(id -u)" -eq 0 ]; then
    echo "Run as your desktop user, without sudo. The script requests log access."
    exit 1
fi
SINCE="6 hours ago"
UNTIL="now"
if [ "$#" -gt 0 ]; then SINCE="$1"; fi
if [ "$#" -gt 1 ]; then UNTIL="$2"; fi
REPORT_DIR="${XDG_STATE_HOME:-$HOME/.local/state}/devos/incidents"
mkdir -p -- "$REPORT_DIR" || exit 1
REPORT=$(mktemp -- "$REPORT_DIR/session-$(date +%Y%m%d-%H%M%S)-XXXXXXXX.txt") || exit 1
PRIV=()
if command -v sudo >/dev/null && sudo -v; then
    PRIV=(sudo -n)
fi
capture() {
    local label="$1"
    shift
    printf '\n===== %s =====\n' "$label"
    timeout 25 "$@" 2>&1
    local status=$?
    if [ "$status" -ne 0 ]; then
        printf '[command exit %s; collection continues]\n' "$status"
    fi
}
if ! {
    printf 'DevOS session incident report\nWindow: %s through %s (PC local time)\n' "$SINCE" "$UNTIL"
    capture "Clock and timezone" timedatectl
    capture "Kernel and uptime" sh -c 'uname -a; uptime; cat /proc/sys/kernel/random/boot_id'
    capture "Session identity" printenv XDG_CURRENT_DESKTOP XDG_SESSION_TYPE DISPLAY WAYLAND_DISPLAY
    capture "Recorded boots" "${PRIV[@]}" journalctl --list-boots --no-pager
    capture "System incident journal" "${PRIV[@]}" journalctl --since "$SINCE" --until "$UNTIL" -n 2500 --no-pager -o short-iso
    capture "User incident journal" journalctl --user --since "$SINCE" --until "$UNTIL" -n 1800 --no-pager -o short-iso
    # journalctl -k implies the current boot and misses earlier incidents.
    capture "Kernel incident journal" "${PRIV[@]}" journalctl _TRANSPORT=kernel --since "$SINCE" --until "$UNTIL" -n 1200 --no-pager -o short-iso
    capture "Desktop launch failures" "${PRIV[@]}" journalctl "_UID=$(id -u)" --since "$SINCE" --until "$UNTIL" --grep='symbol lookup error|Qt_6_PRIVATE_API|Failed to launch process|org\.freedesktop\.DBus\.Error\.NoReply|StartTransientUnit' -n 500 --no-pager -o short-iso
    capture "OOM services" "${PRIV[@]}" journalctl -u systemd-oomd -u earlyoom --since "$SINCE" --until "$UNTIL" -n 400 --no-pager -o short-iso
    capture "Crash metadata" "${PRIV[@]}" coredumpctl list --since "$SINCE" --until "$UNTIL" --no-pager
    capture "Coredump journal metadata" "${PRIV[@]}" journalctl -t systemd-coredump --since "$SINCE" --until "$UNTIL" -n 200 --no-pager -o short-iso
    capture "Crash handler configuration" sh -c 'cat /proc/sys/kernel/core_pattern; command -v coredumpctl; ls -lh /var/crash /var/lib/systemd/coredump'
    capture "Compositor journal" journalctl --user -u plasma-kwin_wayland.service --since "$SINCE" --until "$UNTIL" -n 250 --no-pager -o short-iso
    capture "Compositor and icon library packages" dpkg-query -W kwin-wayland libkf6iconthemes6 libkf6iconwidgets6
    capture "Package database audit (current state)" dpkg --audit
    capture "Installed Qt package versions and APT sources (current state)" apt-cache policy libqt6gui6 libqt6core6t64 konsole kwin-wayland
    capture "Qt library package checksum verification (current state)" dpkg --verify libqt6gui6 libqt6core6t64
    capture "Recent dpkg transactions" "${PRIV[@]}" tail -n 300 /var/log/dpkg.log
    capture "Scheduled desktop runtime checks" "${PRIV[@]}" journalctl -u devos-desktop-health.service --since "$SINCE" --until "$UNTIL" -n 100 --no-pager -o short-iso
    capture "Previous boot final warnings" "${PRIV[@]}" journalctl -b -1 -p warning -n 300 --no-pager -o short-iso
    capture "System failed services" systemctl --failed --no-pager
    capture "User failed services" systemctl --user --failed --no-pager
    capture "Desktop compositor and Xwayland services" systemctl --user status plasma-kwin_wayland.service plasma-kwin_x11.service plasma-plasmashell.service --no-pager
    capture "Memory and swap now" sh -c 'free -h; swapon --show; cat /proc/pressure/memory; cat /proc/pressure/io'
    capture "OOM monitored groups" oomctl
    capture "App memory limits" systemctl --user show app.slice background.slice -p MemoryCurrent -p MemoryPeak -p MemoryHigh -p MemoryMax -p ManagedOOMMemoryPressure -p ManagedOOMSwap -p OOMPolicy -p Result
    capture "App slice configuration" systemctl --user cat app.slice background.slice
    capture "AI service configuration" systemctl cat devos-ai-core.service
    capture "AI service journal" "${PRIV[@]}" journalctl -u devos-ai-core.service --since "$SINCE" --until "$UNTIL" -n 180 --no-pager -o short-iso
    capture "Graphics hardware" lspci -nnk
    capture "Disk space" df -hT
    capture "Processes and cgroup membership" ps -eo pid,ppid,comm,stat,rss,cgroup --sort=-rss
    capture "Chrome watcher status" systemctl --user status devos-browser-profiles.service --no-pager
    capture "X11 window mapping" wmctrl -lxp
    capture "Root active-window properties" xprop -root _NET_CLIENT_LIST _NET_ACTIVE_WINDOW
    capture "Chrome watcher journal" journalctl --user -u devos-browser-profiles.service --since "$SINCE" --until "$UNTIL" -n 200 --no-pager -o short-iso
    capture "Installed component fingerprints" sha256sum /usr/local/share/devos/components/browser/chrome_profiles.py /usr/local/share/devos/components/assistant/engine.py /usr/local/bin/devos-tray-overflow
    capture "Taskbar launchers" python3 -c '
from pathlib import Path
import os
p = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home()/".config")))/"plasma-org.kde.plasma.desktop-appletsrc"
section = ""
if p.exists():
    for line in p.read_text(errors="replace").splitlines():
        if line.startswith("["):
            section = line
        elif line.startswith(("launchers=", "plugin=org.kde.plasma.icontasks", "groupingStrategy=", "separateLaunchers=")):
            print(section, line)
'
    capture "Chrome profile keys and photo availability" python3 -c '
import json
from pathlib import Path
p = Path.home()/".config/google-chrome/Local State"
if p.exists():
    profile = json.loads(p.read_text()).get("profile", {})
    print("last_used:", profile.get("last_used"))
    print("last_active_profiles:", profile.get("last_active_profiles"))
    for key, info in profile.get("info_cache", {}).items():
        name = info.get("gaia_picture_file_name", "")
        print("key:", key, "photo_exists:", bool(name and (p.parent/key/Path(name).name).is_file()))
'
    printf '\nCollection complete. Original journals were left intact.\n'
} > "$REPORT" 2>&1; then
    printf 'Report could not be fully written: %s\n' "$REPORT" >&2
    exit 1
fi
printf '\nSaved report:\n%s\n' "$REPORT"
printf 'It can contain application names, paths, and log text. Review before sharing.\n'
