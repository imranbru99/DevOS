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
sudo install -D -m 0644 "$work/oomd.conf" /etc/systemd/oomd.conf.d/60-devos-anti-freeze.conf
sudo install -D -m 0644 "$work/60-devos-anti-freeze.conf" /etc/systemd/journald.conf.d/60-devos-anti-freeze.conf
sudo install -D -m 0644 "$work/60-devos-watchdog.conf" /etc/systemd/system.conf.d/60-devos-watchdog.conf
sudo install -D -m 0644 "$work/session-anti-freeze.conf" /etc/systemd/user/session.slice.d/30-devos-anti-freeze.conf
sudo install -D -m 0644 "$work/app-anti-freeze.conf" /etc/systemd/user/app.slice.d/30-devos-anti-freeze.conf
sudo install -D -m 0755 "$work/devos-freeze-check" /usr/local/bin/devos-freeze-check
sudo ln -sfn /usr/local/bin/devos-freeze-check /usr/bin/devos-freeze-check
sudo install -D -m 0755 "$work/devos-stable-graphics" /usr/local/bin/devos-stable-graphics

failed=0
run_step() {
    local label="$1"
    shift
    if ! "$@"; then
        printf 'Incomplete: %s\n' "$label" >&2
        failed=1
    fi
}

# Intel PCI hardware can also be using xe or an unbound GPU.
if compgen -G '/sys/bus/pci/drivers/i915/*:*:*.*' >/dev/null; then
    run_step 'Stage the i915 workaround and reload watchdog configuration' sudo /usr/local/bin/devos-stable-graphics
else
    run_step 'Reload PID 1 watchdog configuration' sudo systemctl daemon-reexec
fi

# Apply kernel anti-freeze parameters immediately without rebooting.
run_step 'Apply kernel settings' sudo sysctl --load=/etc/sysctl.d/99-devos-anti-freeze.conf

# Ensure persistent journald directory and fast 5-second flush.
sudo mkdir -p /var/log/journal
run_step 'Prepare the persistent journal directory' sudo systemd-tmpfiles --create --prefix /var/log/journal
run_step 'Reload journald configuration' sudo systemctl restart systemd-journald.service
run_step 'Flush journal to persistent storage' sudo journalctl --flush

# Activate fast OOM protection, zram compressed swap, and thermal protection.
run_step 'Enable systemd-oomd' sudo systemctl enable --now systemd-oomd.service
run_step 'Apply the oomd settings' sudo systemctl restart systemd-oomd.service
for optional_unit in zramswap.service thermald.service; do
    if [ "$(systemctl show "$optional_unit" --property=LoadState --value)" = loaded ]; then
        run_step "Enable $optional_unit" sudo systemctl enable --now "$optional_unit"
    fi
done
run_step 'Reload desktop slice configuration' systemctl --user daemon-reload
run_step 'Verify current boot' sudo /usr/bin/devos-freeze-check --boot=0

if (( failed )); then
    printf '\nDevOS Freeze Shield configuration installed with incomplete activation. See messages above.\n' >&2
    exit 1
fi
printf '\nDevOS Freeze Shield configuration applied. See the watchdog device and kernel status above.\n'
