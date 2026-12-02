#!/usr/bin/env bash
# Update visible DevOS desktop labels without restarting the running session.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-branding-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"
files=(desktop/branding.py settings/disk_doctor_gui.py optimizer/optimizer.py
       voicetype/voicetype.py features/features_gui.py features/features_cli.py features/feature_catalog.py app_friendly_names.py)
for file in "${files[@]}"; do
    mkdir -p "$work/$(dirname "$file")"
    curl -fLsS "$base/components/$file" -o "$work/$file"
    /usr/bin/python3 -m py_compile "$work/$file"
done
curl -fLsS "$base/build/includes.chroot/usr/local/sbin/devos-debrand-desktop" -o "$work/debrand"
curl -fLsS "$base/build/includes.chroot/etc/xdg/autostart/devos-desktop-branding.desktop" -o "$work/autostart.desktop"
curl -fLsS "$base/build/includes.chroot/usr/local/bin/devos-editor" -o "$work/devos-editor"
bash -n "$work/debrand" "$work/devos-editor"
for size in 48 128 256; do
    curl -fLsS "$base/build/includes.chroot/usr/share/icons/hicolor/${size}x${size}/apps/devos-code-editor.png" -o "$work/editor-$size.png"
done
curl -fLsS "$base/build/includes.chroot/usr/share/icons/hicolor/scalable/apps/devos-code-editor.svg" -o "$work/editor.svg"
for file in "${files[@]}"; do
    sudo install -D -m 0644 "$work/$file" "/usr/local/share/devos/components/$file"
done
sudo install -m 0755 "$work/debrand" /usr/local/sbin/devos-debrand-desktop
sudo install -m 0755 "$work/devos-editor" /usr/local/bin/devos-editor
for size in 48 128 256; do
    sudo install -D -m 0644 "$work/editor-$size.png" "/usr/share/icons/hicolor/${size}x${size}/apps/devos-code-editor.png"
done
sudo install -D -m 0644 "$work/editor.svg" /usr/share/icons/hicolor/scalable/apps/devos-code-editor.svg
sudo install -D -m 0644 "$work/autostart.desktop" /etc/xdg/autostart/devos-desktop-branding.desktop
sudo /usr/bin/python3 -c 'import sys; sys.path.insert(0,"/usr/local/share/devos/components/desktop"); import branding; branding.disable_donation("/etc/xdg", mode=0o644)'
/usr/bin/python3 /usr/local/share/devos/components/desktop/branding.py --apply-user
sudo /bin/bash /usr/local/sbin/devos-debrand-desktop
for refresh in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$refresh" >/dev/null; then "$refresh" >/dev/null 2>&1; break; fi
done
report="$HOME/devos-desktop-branding-audit.json"
/usr/bin/python3 /usr/local/share/devos/components/desktop/branding.py --audit-root / > "$report"
printf '\nDevOS desktop branding updated. No applications or desktop services were restarted.\nReopen Settings/apps; shell wording refreshes at your next normal sign-in.\nRemaining label candidates: %s\n' "$report"
