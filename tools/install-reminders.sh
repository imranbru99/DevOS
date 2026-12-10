#!/usr/bin/env bash
# Install DevOS Reminders (premium UI + harmonic chime + DevOS neural voice) onto a running DevOS PC.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then
    echo 'Run as your desktop user, without sudo (sudo will be prompted automatically).' >&2
    exit 1
fi
revision="${1:?Usage: install-reminders.sh COMMIT}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac

work="$(mktemp -d /tmp/devos-reminders-install.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
raw="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"

mkdir -p "$work/reminders"
for py in __init__.py store.py audio.py daemon.py app.py; do
    curl -fLsS "$raw/components/reminders/$py" -o "$work/reminders/$py"
done
curl -fLsS "$raw/build/includes.chroot/usr/local/bin/devos-reminders" -o "$work/devos-reminders"
curl -fLsS "$raw/build/includes.chroot/usr/share/applications/devos-reminders.desktop" -o "$work/devos-reminders.desktop"
curl -fLsS "$raw/build/includes.chroot/usr/share/icons/hicolor/scalable/apps/devos-reminders.svg" -o "$work/devos-reminders.svg"
curl -fLsS "$raw/build/includes.chroot/usr/lib/systemd/user/devos-reminders.service" -o "$work/devos-reminders.service"

bash -n "$work/devos-reminders"
/usr/bin/python3 -m py_compile \
    "$work/reminders/__init__.py" \
    "$work/reminders/store.py" \
    "$work/reminders/audio.py" \
    "$work/reminders/daemon.py" \
    "$work/reminders/app.py"

sudo mkdir -p /usr/local/share/devos/components/reminders
for py in __init__.py store.py audio.py daemon.py app.py; do
    sudo install -m 0644 "$work/reminders/$py" "/usr/local/share/devos/components/reminders/$py"
done
sudo install -m 0755 "$work/devos-reminders" /usr/local/bin/devos-reminders
sudo install -D -m 0644 "$work/devos-reminders.desktop" /usr/share/applications/devos-reminders.desktop
sudo install -D -m 0644 "$work/devos-reminders.svg" /usr/share/icons/hicolor/scalable/apps/devos-reminders.svg
sudo install -D -m 0644 "$work/devos-reminders.service" /usr/lib/systemd/user/devos-reminders.service

if command -v update-desktop-database >/dev/null 2>&1; then
    sudo update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
fi
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    sudo gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
fi
for sycoca in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$sycoca" >/dev/null 2>&1; then
        "$sycoca" >/dev/null 2>&1 || true
        break
    fi
done

if command -v systemctl >/dev/null 2>&1; then
    systemctl --user daemon-reload >/dev/null 2>&1 || true
    systemctl --user enable --now devos-reminders.service >/dev/null 2>&1 || true
    systemctl --user restart devos-reminders.service >/dev/null 2>&1 || true
fi

# Warm up the studio chime WAV cache right away.
/usr/bin/python3 -c "import sys; sys.path.insert(0, '/usr/local/share/devos/components/reminders'); import audio; audio.chime_wav_path('aurora')" >/dev/null 2>&1 || true

printf '\nDevOS Reminders installed!\n'
printf '  • Open from Start menu: Reminders\n'
printf '  • Or run: devos-reminders\n'
printf '  • Quick CLI: devos-reminders add 15 "Check Cloud PC"\n'
printf '  • Test voice: devos-reminders test "Hello, time for a break"\n'
printf 'Background alert service (devos-reminders.service) is running.\n'

if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ]; then
    nohup /usr/local/bin/devos-reminders >/dev/null 2>&1 &
fi
