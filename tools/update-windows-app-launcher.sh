#!/usr/bin/env bash
# Repair Windows App window detection without clearing Microsoft profile data.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
work="$(mktemp -d /tmp/devos-winapp-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
target=/usr/local/share/devos/components/cloudpc/browser_launch.py
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/$revision/components/cloudpc/browser_launch.py" -o "$work/browser_launch.py"
/usr/bin/python3 -m py_compile "$work/browser_launch.py"
sudo install -m 0644 "$work/browser_launch.py" "$target"
printf '\nInstalled Windows App profile-selection repair. Profiles and logins were preserved.\n'
printf 'Opening Windows App; no existing applications will be terminated.\n'
/usr/local/bin/devos-windows-app
