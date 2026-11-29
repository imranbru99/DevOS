#!/usr/bin/env bash
# Install the safe launcher without touching open browsers or profile data.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid Git revision' >&2; exit 2 ;; esac
work="$(mktemp -d /tmp/devos-chrome-stability.XXXXXX)"
trap 'rm -rf -- "$work"' EXIT
base="https://raw.githubusercontent.com/imranbru99/DevOS/${revision}"
curl -fLsS "$base/build/includes.chroot/usr/local/bin/devos-browser" -o "$work/devos-browser"
curl -fLsS "$base/tools/collect-chrome-crash-report.sh" -o "$work/report.sh"
bash -n "$work/devos-browser"
bash -n "$work/report.sh"
sudo install -m 0755 "$work/devos-browser" /usr/local/bin/devos-browser
printf 'Installed safe Chrome launcher. Open browsers were left running.\n'
bash "$work/report.sh" "${2:-2 hours ago}" "${3:-now}"
