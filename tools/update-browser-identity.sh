#!/usr/bin/env bash
# Existing installations: install the same opt-in setting as the installer.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
choice="${2:---gui}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
case "$choice" in default|windows|macos|--gui) ;; *) echo 'Choose default, windows or macos.' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-browser-identity.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"
for file in identity.py web_browser.py; do
    curl -fLsS "$base/components/browser/$file" -o "$work/$file"
    /usr/bin/python3 -m py_compile "$work/$file"
done
curl -fLsS "$base/components/settings/settings_ui.py" -o "$work/settings_ui.py"
/usr/bin/python3 -m py_compile "$work/settings_ui.py"
curl -fLsS "$base/build/includes.chroot/usr/local/lib/devos/chrome-app-windows" -o "$work/chrome-app-windows"
curl -fLsS "$base/build/includes.chroot/usr/local/bin/devos-browser-identity" -o "$work/devos-browser-identity"
curl -fLsS "$base/build/includes.chroot/usr/share/applications/devos-browser-identity.desktop" -o "$work/devos-browser-identity.desktop"
bash -n "$work/chrome-app-windows" "$work/devos-browser-identity"
for file in identity.py web_browser.py; do
    sudo install -D -m 0644 "$work/$file" "/usr/local/share/devos/components/browser/$file"
done
sudo install -D -m 0644 "$work/settings_ui.py" /usr/local/share/devos/components/settings/settings_ui.py
sudo install -D -m 0755 "$work/devos-browser-identity" /usr/local/bin/devos-browser-identity
sudo install -D -m 0644 "$work/devos-browser-identity.desktop" /usr/share/applications/devos-browser-identity.desktop
sudo install -D -m 0755 "$work/chrome-app-windows" /usr/local/lib/devos/chrome-app-windows
# Update only the already-managed diversion; never replace a vendor binary.
if [ -x /opt/google/chrome/google-chrome.devos-real ] && grep -q '^# DEVOS-APP-WINDOWS' /opt/google/chrome/google-chrome 2>/dev/null; then
    sudo install -m 0755 "$work/chrome-app-windows" /opt/google/chrome/google-chrome
else
    echo 'Chrome is not using the DevOS managed launcher; its identity remains unchanged.'
fi
command -v update-desktop-database >/dev/null && update-desktop-database /usr/share/applications >/dev/null 2>&1 || true
for refresh in kbuildsycoca6 kbuildsycoca5; do
    if command -v "$refresh" >/dev/null; then "$refresh" >/dev/null 2>&1; break; fi
done
/usr/local/bin/devos-browser-identity "$choice"
echo 'Save browser work and fully exit/reopen browsers to apply. No browser was closed. Chrome changes User-Agent only; this is not an anonymity guarantee.'
