#!/usr/bin/env bash
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-photos-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"
curl -fLsS "$base/components/photos/photos.py" -o "$work/photos.py"
curl -fLsS "$base/components/photos/defaults.py" -o "$work/defaults.py"
curl -fLsS "$base/components/features/feature_catalog.py" -o "$work/feature_catalog.py"
curl -fLsS "$base/build/includes.chroot/usr/local/bin/devos-photos" -o "$work/devos-photos"
curl -fLsS "$base/build/includes.chroot/usr/share/applications/devos-photos.desktop" -o "$work/devos-photos.desktop"
/usr/bin/python3 -m py_compile "$work/photos.py"
/usr/bin/python3 -m py_compile "$work/defaults.py"
/usr/bin/python3 -m py_compile "$work/feature_catalog.py"
/usr/bin/python3 -c 'from PyQt5 import QtCore, QtGui, QtWidgets'
bash -n "$work/devos-photos"
sudo install -D -m 0644 "$work/photos.py" /usr/local/share/devos/components/photos/photos.py
sudo install -D -m 0644 "$work/defaults.py" /usr/local/share/devos/components/photos/defaults.py
sudo install -D -m 0644 "$work/feature_catalog.py" /usr/local/share/devos/components/features/feature_catalog.py
sudo install -m 0755 "$work/devos-photos" /usr/local/bin/devos-photos
sudo install -m 0644 "$work/devos-photos.desktop" /usr/share/applications/devos-photos.desktop
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
install -m 0644 "$work/devos-photos.desktop" "$apps/devos-photos.desktop"
/usr/bin/python3 /usr/local/share/devos/components/photos/defaults.py
command -v update-desktop-database >/dev/null && update-desktop-database "$apps" || true
for refresh in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$refresh" >/dev/null; then "$refresh" >/dev/null 2>&1; break; fi
done
echo 'Installed DevOS Photos with direct wheel zoom. Existing editor windows were left open. Reopen your image from File Explorer, or run devos-photos /path/to/image.jpg.'
