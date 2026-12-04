#!/usr/bin/env bash
set -euo pipefail
revision="${1:?Pass the published commit}"
[[ "$revision" =~ ^[0-9a-fA-F]{7,40}$ ]] || exit 2
work="$(mktemp -d /tmp/devos-dialog-ui.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
target=/usr/local/share/devos/components
mkdir -p "$work/$(dirname "dialog_surface.py")"
curl -fLsS --proto "=https" --tlsv1.2 "https://raw.githubusercontent.com/imranbru99/DevOS/$revision/components/dialog_surface.py" -o "$work/dialog_surface.py"
printf "%s  %s\n" "2f31a635a85e032c3396c093b56ad7bcc22ec6d5f0ee40775b57c78127f063b9" "$work/dialog_surface.py" | sha256sum -c -
python3 -m py_compile "$work/dialog_surface.py"
mkdir -p "$work/$(dirname "devos_appearance.py")"
curl -fLsS --proto "=https" --tlsv1.2 "https://raw.githubusercontent.com/imranbru99/DevOS/$revision/components/devos_appearance.py" -o "$work/devos_appearance.py"
printf "%s  %s\n" "6402c02163297701f48713ff19f742b1891bc101ddd4262e219295589573162e" "$work/devos_appearance.py" | sha256sum -c -
python3 -m py_compile "$work/devos_appearance.py"
mkdir -p "$work/$(dirname "settings/settings_ui.py")"
curl -fLsS --proto "=https" --tlsv1.2 "https://raw.githubusercontent.com/imranbru99/DevOS/$revision/components/settings/settings_ui.py" -o "$work/settings/settings_ui.py"
printf "%s  %s\n" "0d2619a45c93612cfb18bcf479de57eb8608f0ec8f0eea116e6ce4ddefcefe25" "$work/settings/settings_ui.py" | sha256sum -c -
python3 -m py_compile "$work/settings/settings_ui.py"
backup="$HOME/.local/state/devos/dialog-ui-backup-$(date +%Y%m%d-%H%M%S)-$$"
mkdir -p "$backup"
chmod 700 "$backup"
if [ -f "$target/dialog_surface.py" ]; then
    mkdir -p "$backup/$(dirname "dialog_surface.py")"
    cp -- "$target/dialog_surface.py" "$backup/dialog_surface.py"
fi
if [ -f "$target/devos_appearance.py" ]; then
    mkdir -p "$backup/$(dirname "devos_appearance.py")"
    cp -- "$target/devos_appearance.py" "$backup/devos_appearance.py"
fi
if [ -f "$target/settings/settings_ui.py" ]; then
    mkdir -p "$backup/$(dirname "settings/settings_ui.py")"
    cp -- "$target/settings/settings_ui.py" "$backup/settings/settings_ui.py"
fi
sudo install -D -m 0644 "$work/dialog_surface.py" "$target/dialog_surface.py"
sudo install -D -m 0644 "$work/devos_appearance.py" "$target/devos_appearance.py"
sudo install -D -m 0644 "$work/settings/settings_ui.py" "$target/settings/settings_ui.py"
printf "\nInstalled DevOS dialog backgrounds and motion. Backup: %s\n" "$backup"
printf "Reopen DevOS apps to load the new UI. No applications were closed.\n"
printf "Current motion preferences are preserved. Enable gentle motion: devos-motion subtle\n"
