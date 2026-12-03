#!/usr/bin/env bash
set -euo pipefail
revision="${1:?Pass the published Git revision}"
choice="${2:---gui}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
case "$choice" in off|subtle|smooth|--gui) ;; *) echo 'Choose off, subtle or smooth.' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-motion-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"
files=(browser/identity.py settings/settings_ui.py settings/motion.py settings/motion_preview.py)
for file in "${files[@]}"; do
    mkdir -p "$work/$(dirname "$file")"
    curl -fLsS "$base/components/$file" -o "$work/$file"
    /usr/bin/python3 -m py_compile "$work/$file"
done
/usr/bin/python3 -c 'from PyQt5 import QtWidgets'
for name in devos-motion devos-browser-identity; do
    curl -fLsS "$base/build/includes.chroot/usr/local/bin/$name" -o "$work/$name"
    curl -fLsS "$base/build/includes.chroot/usr/share/applications/$name.desktop" -o "$work/$name.desktop"
    bash -n "$work/$name"
done
for file in "${files[@]}"; do
    sudo install -D -m 0644 "$work/$file" "/usr/local/share/devos/components/$file"
done
for name in devos-motion devos-browser-identity; do
    sudo install -m 0755 "$work/$name" "/usr/local/bin/$name"
    sudo install -m 0644 "$work/$name.desktop" "/usr/share/applications/$name.desktop"
done
for refresh in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$refresh" >/dev/null; then "$refresh" >/dev/null 2>&1; break; fi
done
echo 'Installed the redesigned Browser Compatibility and Motion settings. Existing browser identity was preserved. No desktop service was restarted.'
/usr/local/bin/devos-motion "$choice"
