#!/usr/bin/env bash
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-editor-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/$revision/build/includes.chroot"
for file in editor-ui.cpp editor-ui.json; do
    curl -fLsS "$base/usr/local/share/devos/editor/$file" -o "$work/$file"
done
curl -fLsS "$base/usr/local/bin/devos-editor" -o "$work/devos-editor"
curl -fLsS "$base/usr/local/sbin/devos-build-editor-ui" -o "$work/devos-build-editor-ui"
curl -fLsS "$base/usr/share/applications/devos-editor.desktop" -o "$work/devos-editor.desktop"
curl -fLsS "$base/usr/share/icons/hicolor/scalable/apps/devos-code-editor.svg" -o "$work/devos-code-editor.svg"
for size in 48 128 256; do
    curl -fLsS "$base/usr/share/icons/hicolor/${size}x${size}/apps/devos-code-editor.png" -o "$work/editor-$size.png"
done
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/$revision/components/app_friendly_names.py" -o "$work/app_friendly_names.py"
/usr/bin/python3 -m py_compile "$work/app_friendly_names.py"
bash -n "$work/devos-editor" "$work/devos-build-editor-ui"
sudo apt-get install -y --no-install-recommends kate g++ pkg-config qt6-base-dev qt6-base-dev-tools
sudo bash "$work/devos-build-editor-ui" "$work"
sudo install -m 0755 "$work/devos-editor" /usr/local/bin/devos-editor
sudo install -D -m 0644 "$work/app_friendly_names.py" /usr/local/share/devos/components/app_friendly_names.py
# User override also fixes already-installed shortcuts and file associations.
apps="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$apps"
install -m 0644 "$work/devos-editor.desktop" "$apps/devos-editor.desktop"
install -m 0644 "$work/devos-editor.desktop" "$apps/org.kde.kate.desktop"
sudo install -m 0644 "$work/devos-editor.desktop" /usr/share/applications/devos-editor.desktop
sudo install -D -m 0644 "$work/devos-code-editor.svg" /usr/share/icons/hicolor/scalable/apps/devos-code-editor.svg
for size in 48 128 256; do
    sudo install -D -m 0644 "$work/editor-$size.png" "/usr/share/icons/hicolor/${size}x${size}/apps/devos-code-editor.png"
done
command -v gtk-update-icon-cache >/dev/null && sudo gtk-update-icon-cache -f -t /usr/share/icons/hicolor >/dev/null 2>&1 || true
command -v update-desktop-database >/dev/null && update-desktop-database "$apps" || true
for refresh in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$refresh" >/dev/null; then "$refresh" >/dev/null 2>&1; break; fi
done
echo 'Installed Code Editor naming and menu styling. Save your work, close all Kate windows normally, then reopen the file. No editor was closed by this update.'
