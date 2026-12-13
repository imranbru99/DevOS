#!/usr/bin/env bash
# Install Cloud Workspace alongside the existing DevOS Windows App.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
overlay="$root/build/includes.chroot"
source="$root/components/cloudpc/workspace.py"
launcher="$overlay/usr/local/bin/devos-cloud-workspace"
desktop="$overlay/usr/share/applications/devos-cloud-workspace.desktop"
test -f "$source" && test -f "$launcher" && test -f "$desktop"
test -r /usr/local/share/devos/components/app_identity.py || {
    echo 'This package requires the existing DevOS app identity runtime.' >&2
    exit 1
}
/usr/bin/python3 -c 'from PyQt5 import QtWidgets'
/usr/bin/python3 -c 'import sys; compile(open(sys.argv[1], "rb").read(), sys.argv[1], "exec")' "$source"
sudo install -D -m 0644 "$source" /usr/local/share/devos/components/cloudpc/workspace.py
sudo install -D -m 0755 "$launcher" /usr/local/bin/devos-cloud-workspace
sudo install -D -m 0644 "$desktop" /usr/share/applications/devos-cloud-workspace.desktop
printf 'Open Cloud Workspace from the DevOS menu or run /usr/local/bin/devos-cloud-workspace.\n'
if ! command -v xfreerdp3 >/dev/null && ! command -v xfreerdp >/dev/null; then
    printf 'For Direct Remote Desktop on DevOS 26.04, install FreeRDP with sudo apt install freerdp-x11.\n'
fi
