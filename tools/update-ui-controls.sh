#!/usr/bin/env bash
set -euo pipefail
revision="${1:?Pass the published Git commit}"
[[ "$revision" =~ ^[0-9a-fA-F]{7,40}$ ]] || exit 2
work="$(mktemp -d)"
trap 'rm -rf -- "$work"' EXIT
target=/usr/local/share/devos/components
mkdir -p "$work/$(dirname 'devos_appearance.py')"
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/devos_appearance.py" -o "$work/devos_appearance.py"
printf '%s  %s\n' 'b2561f46c63321563f53a298d10808b79fe53fd01d664c591023e7bdcc6d418e' "$work/devos_appearance.py" | sha256sum -c -
python3 -m py_compile "$work/devos_appearance.py"
mkdir -p "$work/$(dirname 'notepad/notepad.py')"
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/notepad/notepad.py" -o "$work/notepad/notepad.py"
printf '%s  %s\n' 'ccf21642308de5c3959aa27eee81b5e1a4337696bbd3647bd236253bc7161fcc' "$work/notepad/notepad.py" | sha256sum -c -
python3 -m py_compile "$work/notepad/notepad.py"
mkdir -p "$work/$(dirname 'islamic/islamic_app.py')"
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/islamic/islamic_app.py" -o "$work/islamic/islamic_app.py"
printf '%s  %s\n' '58516f30dc7f69efe139a57f5f8396d564c3d41b9194d05289b5fc2805f8d666' "$work/islamic/islamic_app.py" | sha256sum -c -
python3 -m py_compile "$work/islamic/islamic_app.py"
mkdir -p "$work/$(dirname 'ai-core/models_gui.py')"
curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/ai-core/models_gui.py" -o "$work/ai-core/models_gui.py"
printf '%s  %s\n' '94528b379099e0d9e148038680700ae58cd95207bff14e4b6d9c36c22f87a5cd' "$work/ai-core/models_gui.py" | sha256sum -c -
python3 -m py_compile "$work/ai-core/models_gui.py"
sudo install -m 0644 "$work/devos_appearance.py" "$target/devos_appearance.py"
sudo install -m 0644 "$work/notepad/notepad.py" "$target/notepad/notepad.py"
sudo install -m 0644 "$work/islamic/islamic_app.py" "$target/islamic/islamic_app.py"
sudo install -m 0644 "$work/ai-core/models_gui.py" "$target/ai-core/models_gui.py"
printf '\nUpdated shared menu, toolbar and navigation styling.\nSave your files and reopen DevOS Qt apps.\nNo applications were closed; your settings and notes were preserved.\n'
