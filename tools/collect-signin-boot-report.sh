#!/usr/bin/env bash
# Read-only report: never changes boot entries, login settings or partitions.
set -u
umask 077
report="$HOME/devos-signin-boot-$(date +%Y%m%d-%H%M%S).txt"
sudo -v || exit 1
capture() {
    printf '\n===== %s =====\n' "$1"
    shift
    "$@" 2>&1 || true
}
{
    capture 'PC local time' date -Is
    capture 'Kernel boot arguments' cat /proc/cmdline
    capture 'Actual root filesystem' findmnt -n -o SOURCE,FSTYPE,OPTIONS /
    capture 'Block devices and mount points' lsblk -o NAME,TYPE,FSTYPE,TRAN,RM,MOUNTPOINTS
    capture 'Live media mount' sh -c 'for path in /cdrom /run/live/medium /run/casper; do findmnt --mountpoint "$path" -o SOURCE,TARGET,FSTYPE; done'
    capture 'Firmware entries (read only)' sudo efibootmgr -v
    capture 'Recent boots' journalctl --list-boots --no-pager
    capture 'SDDM and installer service this boot' sudo journalctl -b -u sddm.service -u devos-force-installer.service --no-pager -n 180
    capture 'SDDM and installer service previous boot' sudo journalctl -b -1 -u sddm.service -u devos-force-installer.service --no-pager -n 100
    capture 'Active installer chooser processes' pgrep -af 'boot_ui.py|devos-live-session|calamares'
    capture 'Login and session selections' sudo sh -c 'for f in /usr/lib/sddm/sddm.conf.d/*.conf /etc/sddm.conf.d/*.conf /etc/sddm.conf /var/lib/sddm/state.conf; do [ -f "$f" ] || continue; echo "--- $f"; grep -E "^\[|^[[:space:]]*(User|Session|Relogin|DisplayServer|RememberLastSession)[[:space:]]*=" "$f"; done'
    capture 'Installed session launchers' sh -c 'for f in /usr/local/share/xsessions/*.desktop /usr/local/share/wayland-sessions/*.desktop /usr/share/xsessions/*.desktop /usr/share/wayland-sessions/*.desktop; do [ -f "$f" ] || continue; echo "--- $f"; grep -E "^(Name|Exec)=" "$f"; done'
    capture 'Installer finalization markers' sudo sh -c 'for f in /var/lib/DevOS/install-finalize.ok /var/lib/DevOS/install-warnings; do [ -f "$f" ] && { echo "--- $f"; tail -n 40 "$f"; }; done'
    capture 'Installed GRUB menu entries' sudo grep -E '^[[:space:]]*(menuentry |linux |linuxefi )' /boot/grub/grub.cfg
} > "$report"
printf '\nSaved: %s\nReview before sharing: contains disk identifiers, account/session names and boot logs.\nNo boot or login settings were changed.\n' "$report"
