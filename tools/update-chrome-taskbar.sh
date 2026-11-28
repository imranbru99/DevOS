#!/usr/bin/env bash
# Update profile taskbar identity support without closing browsers or the desktop.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid Git revision' >&2; exit 2 ;; esac
work="$(mktemp -d /tmp/devos-chrome-update.XXXXXX)"
trap 'rm -rf -- "$work"' EXIT
source_url="https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/browser/chrome_profiles.py"
target=/usr/local/share/devos/components/browser/chrome_profiles.py
curl -fLsS "$source_url" -o "$work/chrome_profiles.py"
/usr/bin/python3 -m py_compile "$work/chrome_profiles.py"
sudo install -m 0644 "$work/chrome_profiles.py" "$target"
/usr/bin/python3 "$target" sync
systemctl --user restart devos-browser-profiles.service
sleep 3
/usr/bin/python3 "$target" diagnose | tee "$HOME/devos-chrome-taskbar-report.txt"
printf '\nSaved: %s/devos-chrome-taskbar-report.txt\nBrowsers were left open.\n' "$HOME"
