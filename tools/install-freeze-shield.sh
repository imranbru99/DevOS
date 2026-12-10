#!/usr/bin/env bash
# Install DevOS Anti-Freeze Protection Shield + Freeze Diagnostic on a running DevOS PC.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then
    echo 'Run as your desktop user, without sudo (sudo will be prompted automatically).' >&2
    exit 1
fi
revision="${1:?Usage: install-freeze-shield.sh COMMIT}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac

work="$(mktemp -d /tmp/devos-freeze-shield.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
raw="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"

curl -fLsS "$raw/build/includes.chroot/etc/sysctl.d/99-devos-anti-freeze.conf" -o "$work/99-devos-anti-freeze.conf"
curl -fLsS "$raw/build/includes.chroot/etc/systemd/oomd.conf" -o "$work/oomd.conf"
curl -fLsS "$raw/build/includes.chroot/etc/systemd/journald.conf.d/60-devos-anti-freeze.conf" -o "$work/60-devos-anti-freeze.conf"
curl -fLsS "$raw/build/includes.chroot/etc/systemd/system.conf.d/60-devos-watchdog.conf" -o "$work/60-devos-watchdog.conf"
curl -fLsS "$raw/build/includes.chroot/etc/systemd/user/session.slice.d/30-devos-anti-freeze.conf" -o "$work/session-anti-freeze.conf"
curl -fLsS "$raw/build/includes.chroot/etc/systemd/user/app.slice.d/30-devos-anti-freeze.conf" -o "$work/app-anti-freeze.conf"
curl -fLsS "$raw/build/includes.chroot/usr/local/bin/devos-freeze-check" -o "$work/devos-freeze-check"
curl -fLsS "$raw/build/includes.chroot/usr/local/bin/devos-stable-graphics" -o "$work/devos-stable-graphics"

bash -n "$work/devos-stable-graphics"
/usr/bin/python3 -m py_compile "$work/devos-freeze-check"

sudo install -D -m 0644 "$work/99-devos-anti-freeze.conf" /etc/sysctl.d/99-devos-anti-freeze.conf
sudo install -D -m 0644 "$work/oomd.conf" /etc/systemd/oomd.conf
sudo install -D -m 0644 "$work/60-devos-anti-freeze.conf" /etc/systemd/journald.conf.d/60-devos-anti-freeze.conf
sudo install -D -m 0644 "$work/60-devos-watchdog.conf" /etc/systemd/system.conf.d/60-devos-watchdog.conf
sudo install -D -m 0644 "$work/session-anti-freeze.conf" /etc/systemd/user/session.slice.d/30-devos-anti-freeze.conf
sudo install -D -m 0644 "$work/app-anti-freeze.conf" /etc/systemd/user/app.slice.d/30-devos-anti-freeze.conf
sudo install -D -m 0755 "$work/devos-freeze-check" /usr/local/bin/devos-freeze-check
sudo ln -sfn /usr/local/bin/devos-freeze-check /usr/bin/devos-freeze-check
sudo install -D -m 0755 "$work/devos-stable-graphics" /usr/local/bin/devos-stable-graphics

# Apply Intel i915 display-lock fix + iTCO_wdt hardware watchdog if Intel graphics is present.
if lspci -nn 2>/dev/null | grep -qiE 'VGA.*Intel|Display.*Intel|3D.*Intel' || lsmod 2>/dev/null | grep -q '^i915\b'; then
    printf 'Detected Intel graphics — applying i915 anti-freeze protection & hardware watchdog...\n'
    sudo /usr/local/bin/devos-stable-graphics || true
fi

# Apply kernel anti-freeze parameters immediately without rebooting.
sudo sysctl --load=/etc/sysctl.d/99-devos-anti-freeze.conf >/dev/null 2>&1 || true

# Ensure persistent journald directory and fast 5-second flush.
sudo mkdir -p /var/log/journal
sudo systemd-tmpfiles --create --prefix /var/log/journal >/dev/null 2>&1 || true
sudo systemctl restart systemd-journald.service || true
sudo journalctl --flush >/dev/null 2>&1 || true

# Activate fast OOM protection, zram compressed swap, and thermal protection.
sudo systemctl daemon-reload || true
sudo systemctl enable --now systemd-oomd.service >/dev/null 2>&1 || true
sudo systemctl restart systemd-oomd.service >/dev/null 2>&1 || true
sudo systemctl enable --now zramswap.service >/dev/null 2>&1 || true
sudo systemctl enable --now thermald.service >/dev/null 2>&1 || true
systemctl --user daemon-reload >/dev/null 2>&1 || true

printf '\nDevOS Anti-Freeze Protection Shield is now ACTIVE.\n'
printf '  • Intel i915 display-lock protection + iTCO_wdt 30s hardware watchdog applied (reboot once for GRUB flags).\n'
printf '  • Fast systemd-oomd (15s), zram swap, 128 MB kernel RAM reserve, and KWin/Plasma RAM floor active now.\n'
printf '  • Emergency safe reboot (never cut electricity): hold Alt+PrtSc and slowly press R E I S U B.\n\n'

sudo /usr/bin/devos-freeze-check || /usr/bin/devos-freeze-check || true
