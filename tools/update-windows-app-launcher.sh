#!/usr/bin/env bash
# Restore the installed Windows App PWA launcher on an existing DevOS installation.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
app_id="${2:-}"
profile="${3:-Default}"
if [ -n "$app_id" ] && { [[ ! "$app_id" =~ ^[a-p]{32}$ ]] || [[ ! "$profile" =~ ^(Default|Profile\ [0-9]+)$ ]]; }; then
    echo 'Pass a valid installed Chrome app ID and profile name.' >&2
    exit 2
fi
work="$(mktemp -d /tmp/devos-winapp-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
raw="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"

curl -fLsS "$raw/build/includes.chroot/usr/local/bin/devos-windows-app" -o "$work/devos-windows-app"
curl -fLsS "$raw/build/includes.chroot/usr/local/bin/devos-pwa" -o "$work/devos-pwa"
curl -fLsS "$raw/components/cloudpc/browser_launch.py" -o "$work/browser_launch.py"
curl -fLsS "$raw/build/includes.chroot/usr/share/applications/devos-web-winapp.desktop" -o "$work/devos-web-winapp.desktop"

bash -n "$work/devos-windows-app"
bash -n "$work/devos-pwa"
/usr/bin/python3 -m py_compile "$work/browser_launch.py"

sudo install -D -m 0644 "$work/browser_launch.py" /usr/local/share/devos/components/cloudpc/browser_launch.py
sudo install -D -m 0644 "$work/devos-web-winapp.desktop" /usr/share/applications/devos-web-winapp.desktop
sudo install -m 0755 "$work/devos-windows-app" /usr/local/bin/devos-windows-app
sudo install -m 0755 "$work/devos-pwa" /usr/local/bin/devos-pwa

if [ -n "$app_id" ]; then
    config="${XDG_CONFIG_HOME:-$HOME/.config}/devos"
    mkdir -p "$config"
    pin=$(mktemp "$config/.windows-app-pwa.XXXXXXXX")
    printf '%s\n%s\n' "$app_id" "$profile" > "$pin"
    mv -fT -- "$pin" "$config/windows-app-pwa"
fi
/usr/bin/python3 -c "import sys; sys.path.insert(0, '/usr/local/share/devos/components/cloudpc'); from browser_launch import restore_menu_entry; restore_menu_entry()"
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database "${XDG_DATA_HOME:-$HOME/.local/share}/applications" >/dev/null 2>&1 || true
fi
printf '\nWindows App launcher restored. Open Windows App from the DevOS menu.\n'
