#!/usr/bin/env bash
# Install an opt-in graphics test without terminating running applications.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
mode="${2:-software}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid Git revision' >&2; exit 2 ;; esac
case "$mode" in software|hardware) ;; *) echo 'Choose software or hardware.' >&2; exit 2 ;; esac
work="$(mktemp -d /tmp/devos-chrome-graphics.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"
curl -fLsS "$base/components/browser/chrome_graphics.py" -o "$work/chrome_graphics.py"
curl -fLsS "$base/build/includes.chroot/usr/local/bin/devos-chrome-graphics" -o "$work/devos-chrome-graphics"
curl -fLsS "$base/build/includes.chroot/usr/local/sbin/devos-chrome-tune" -o "$work/devos-chrome-tune"
/usr/bin/python3 -m py_compile "$work/chrome_graphics.py"
bash -n "$work/devos-chrome-graphics"
bash -n "$work/devos-chrome-tune"
sudo install -m 0644 "$work/chrome_graphics.py" /usr/local/share/devos/components/browser/chrome_graphics.py
sudo install -m 0755 "$work/devos-chrome-graphics" /usr/local/bin/devos-chrome-graphics
sudo install -m 0755 "$work/devos-chrome-tune" /usr/local/sbin/devos-chrome-tune
sudo /usr/local/bin/devos-chrome-graphics "$mode"
