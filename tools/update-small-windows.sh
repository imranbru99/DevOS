#!/usr/bin/env bash
set -euo pipefail

revision="${1:?Pass the 40-character GitHub commit ID.}"
[[ "$revision" =~ ^[0-9a-fA-F]{40}$ ]] || { echo 'Expected a full Git commit ID.' >&2; exit 2; }
if (( $# > 2 )) || [[ -n "${2:-}" && "$2" != --check ]]; then
    echo 'Usage: bash update-small-windows.sh COMMIT [--check]' >&2
    exit 2
fi
if [[ "${2:-}" != --check ]]; then
    if (( EUID == 0 )); then
        echo 'Run as your DevOS desktop user. The installer will ask for sudo.' >&2
        exit 1
    fi
    if [[ ! -x /usr/local/bin/devos-files ]]; then
        echo 'DevOS File Explorer was not found at /usr/local/bin/devos-files.' >&2
        exit 1
    fi
fi

bundle="$(mktemp -d /tmp/devos-small-windows.XXXXXXXX)"
trap 'rm -rf -- "$bundle"' EXIT
raw="https://raw.githubusercontent.com/imranbru99/DevOS/$revision"
curl --fail --silent --show-error --location --proto '=https' --retry 2 \
    "$raw/build/includes.chroot/usr/local/bin/devos-files" -o "$bundle/devos-files"
for name in devos_appearance.py devos_dialogs.py; do
    curl --fail --silent --show-error --location --proto '=https' --retry 2 \
        "$raw/components/$name" -o "$bundle/$name"
done
(
    cd "$bundle"
    sha256sum --check --strict <<'SHA'
391acffc7c7bd3b7a63224a48692e92158121969c647a075ad29d896b3724698  devos-files
a024435fc639c7cb09a6667dd4c9801c399f9fd49b632b32b6a439fe83991a49  devos_appearance.py
51a639ed164bb733baabee23754c97af4faa799323faa5eca33dec02927631ec  devos_dialogs.py
SHA
)
/usr/bin/python3 - "$bundle" <<'PY'
from pathlib import Path
import sys

bundle = Path(sys.argv[1])
for name in ("devos-files", "devos_appearance.py", "devos_dialogs.py"):
    path = bundle / name
    compile(path.read_bytes(), str(path), "exec")
print("All three Python files compiled.")
PY
[[ "${2:-}" != --check ]] || exit 0

components=/usr/local/share/devos/components
user_components="$HOME/.local/share/devos/components"
explorer=/usr/local/bin/devos-files
breeze=/etc/xdg/breezerc
modules=(devos_appearance.py devos_dialogs.py)

/usr/bin/python3 -c 'from PyQt5 import QtWidgets'
sudo -v
backup="$(mktemp -d "$HOME/devos-small-windows-backup.XXXXXXXX")"
printf 'Backup folder: %s\n' "$backup"
mkdir -p "$backup/system"
for file in "$explorer" "$components/devos_appearance.py" "$components/devos_dialogs.py" "$breeze"; do
    if sudo test -e "$file" || sudo test -L "$file"; then
        sudo cp -a --parents -- "$file" "$backup/system"
    fi
done

use_override=false
if [[ -f "$user_components/devos_appearance.py" || -f "$user_components/devos_dialogs.py" ]]; then
    use_override=true
    for name in "${modules[@]}"; do
        if [[ -e "$user_components/$name" || -L "$user_components/$name" ]]; then
            cp -a -- "$user_components/$name" "$backup/$name"
        fi
    done
fi

system_updates=()
user_updates=()
restore_after_error() {
    status=$?
    trap - ERR
    set +e
    printf '%s\n' 'Installation failed. Restoring the previous files.' >&2
    for file in "${system_updates[@]}"; do
        if sudo test -e "$backup/system$file" || sudo test -L "$backup/system$file"; then
            sudo cp -a --remove-destination -- "$backup/system$file" "$file"
        else
            sudo rm -f -- "$file"
        fi
    done
    for name in "${user_updates[@]}"; do
        if [[ -e "$backup/$name" || -L "$backup/$name" ]]; then
            cp -a --remove-destination -- "$backup/$name" "$user_components/$name"
        else
            rm -f -- "$user_components/$name"
        fi
    done
    exit "$status"
}
trap restore_after_error ERR

for name in "${modules[@]}"; do
    system_updates+=("$components/$name")
    sudo install -D -m 0644 -- "$bundle/$name" "$components/$name"
    if [[ "$use_override" == true ]]; then
        user_updates+=("$name")
        install -m 0644 -- "$bundle/$name" "$user_components/$name"
    fi
done
system_updates+=("$explorer")
sudo install -m 0755 -- "$bundle/devos-files" "$explorer"
if [[ -f "$breeze" ]] && grep -qx 'MenuOpacity=92' "$breeze"; then
    system_updates+=("$breeze")
    sudo sed -i '/^\[Style\]/,/^\[/s/^MenuOpacity=92$/MenuOpacity=97/' "$breeze"
fi
printf '\nInstalled. Close and reopen File Explorer and other open DevOS apps.\n'