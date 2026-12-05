#!/usr/bin/env bash
# App-only preview packages. This does not update the OS base or shared dialog UI.
set -euo pipefail
choice="${1:-all}"
case "$choice" in explorer|pdf|all) ;; *) echo 'Usage: bash update-app-ui-preview.sh [explorer|pdf|all]' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then
    echo 'Run as your desktop user, without sudo; installers request sudo when needed.' >&2
    exit 1
fi
for tool in curl tar sha256sum python3; do
    command -v "$tool" >/dev/null || { echo "Required command missing: $tool" >&2; exit 1; }
done
version=v26.04.3-ui-preview.20261206
base="https://github.com/imranbru99/DevOS/releases/download/$version"
work="$(mktemp -d /tmp/devos-app-ui.XXXXXXXX)"
trap 'rm -rf -- "$work"' EXIT
update_app() {
    local app="$1" asset digest
    case "$app" in
        explorer)
            asset=devos-explorer-ui-v2.tar.gz
            digest=b340f4355fa9fcdf02477153abc551cf58715ab60fef8d966070b9c1101ddf66
            ;;
        pdf)
            asset=devos-pdf-reader.tar.gz
            digest=7418c42750332eb8a5d6de07ce441a31628af225f34e6206af5323a8a034e504
            ;;
    esac
    printf '\nDownloading %s (%s)\n' "$app" "$version"
    curl --fail --location --show-error --retry 2 --proto '=https' --tlsv1.2 "$base/$asset" -o "$work/$asset"
    printf '%s  %s\n' "$digest" "$work/$asset" | sha256sum --check --status
    mkdir "$work/$app"
    tar --extract --gzip --file "$work/$asset" --directory "$work/$app" --no-same-owner --no-same-permissions
    bash "$work/$app/install.sh"
}
if [ "$choice" = all ]; then
    update_app explorer
    update_app pdf
else
    update_app "$choice"
fi
printf '\nSelected preview updates installed. Reopen the updated apps when convenient.\n'
printf 'Keep each printed rollback command. No applications were closed.\n'
