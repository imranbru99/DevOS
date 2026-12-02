#!/usr/bin/env bash
# Repair icon-view filename contrast without changing user settings.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid revision' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-explorer-update.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/$revision/build/includes.chroot/usr/local/bin/devos-files" -o "$work/devos-files"
/usr/bin/python3 -m py_compile "$work/devos-files"
sudo install -m 0755 "$work/devos-files" /usr/local/bin/devos-files
echo 'Installed filename contrast repair. Close and reopen File Explorer. Open windows were left running.'
