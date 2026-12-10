#!/usr/bin/env bash
# Repair Windows App icon identity and isolate it from Chrome rules without clearing Microsoft logins.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
work="$(mktemp -d /tmp/devos-winapp-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
raw="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"

curl -fLsS "$raw/build/includes.chroot/usr/local/bin/devos-windows-app" -o "$work/devos-windows-app"
curl -fLsS "$raw/components/cloudpc/browser_launch.py" -o "$work/browser_launch.py"
curl -fLsS "$raw/components/cloudpc/launchers.py" -o "$work/launchers.py"
curl -fLsS "$raw/components/browser/chrome_profiles.py" -o "$work/chrome_profiles.py"
curl -fLsS "$raw/build/includes.chroot/usr/local/lib/devos/chrome-app-windows" -o "$work/chrome-app-windows"
curl -fLsS "$raw/build/includes.chroot/usr/local/sbin/devos-chrome-tune" -o "$work/devos-chrome-tune"

bash -n "$work/devos-windows-app" "$work/chrome-app-windows" "$work/devos-chrome-tune"
/usr/bin/python3 -m py_compile "$work/browser_launch.py" "$work/launchers.py" "$work/chrome_profiles.py"

sudo install -m 0755 "$work/devos-windows-app" /usr/local/bin/devos-windows-app
sudo install -m 0644 "$work/browser_launch.py" /usr/local/share/devos/components/cloudpc/browser_launch.py
sudo install -m 0644 "$work/launchers.py" /usr/local/share/devos/components/cloudpc/launchers.py
sudo install -m 0644 "$work/chrome_profiles.py" /usr/local/share/devos/components/browser/chrome_profiles.py
sudo install -m 0755 "$work/chrome-app-windows" /usr/local/lib/devos/chrome-app-windows
if [ -x /opt/google/chrome/google-chrome.devos-real ]; then
    sudo install -m 0755 "$work/chrome-app-windows" /opt/google/chrome/google-chrome
fi
sudo install -m 0755 "$work/devos-chrome-tune" /usr/local/sbin/devos-chrome-tune
sudo /usr/local/sbin/devos-chrome-tune || true

/usr/bin/python3 -c "import sys; sys.path.insert(0, '/usr/local/share/devos/components/browser'); import chrome_profiles; chrome_profiles.repair_windows_app_launcher()" || true
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${XDG_DATA_HOME:-$HOME/.local/share}/applications" >/dev/null 2>&1 || true
fi
if systemctl --user is-active --quiet devos-browser-profiles.service 2>/dev/null; then
    systemctl --user restart devos-browser-profiles.service || true
fi

printf '\nInstalled Windows App icon & Chrome-isolation repair. Profiles and logins were preserved.\n'
printf 'Opening Windows App; no existing applications will be terminated.\n'
/usr/local/bin/devos-windows-app
