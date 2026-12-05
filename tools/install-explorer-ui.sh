#!/usr/bin/env bash
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user; installation requests sudo.' >&2; exit 1; fi
folder="$(cd -- "$(dirname -- "$0")" && pwd)"
source="$folder/devos-files"
printf '%s  %s\n' 'daf12036fddbf5cfec20952a6ee64ad721051701c3168bd81f346b5f19ce421a' "$source" | sha256sum -c -
/usr/bin/python3 -m py_compile "$source"
backup="/usr/local/bin/devos-files.before-fluent-$(date +%Y%m%d-%H%M%S)-$$"
sudo cp -p -- /usr/local/bin/devos-files "$backup"
sudo install -m 0755 "$source" /usr/local/bin/devos-files
printf '\nExplorer updated. Reopen File Explorer. No apps were closed.\n'
printf 'Rollback: sudo install -m 0755 %s /usr/local/bin/devos-files\n' "$backup"
