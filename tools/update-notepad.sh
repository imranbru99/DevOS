#!/usr/bin/env bash
set -euo pipefail
revision="${1:?Pass the published Git commit}"
[[ "$revision" =~ ^[0-9a-fA-F]{7,40}$ ]] || exit 2
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/notepad/notepad.py" -o "$work/notepad.py"
python3 -m py_compile "$work/notepad.py"
sudo install -m 0644 "$work/notepad.py" /usr/local/share/devos/components/notepad/notepad.py
printf 'Updated Notepad. Save your files, close Notepad normally, then reopen it.\nYour session and settings were left intact.\n'
