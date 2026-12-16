#!/usr/bin/env bash
set -euo pipefail
rev=${1:?Specify a full DevOS commit}
[[ $rev =~ ^[a-f0-9]{40}$ ]] || exit 2
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
cd "$work"
for path in build/includes.chroot/usr/local/bin/devos-chrome-log \
            build/includes.chroot/etc/systemd/system/devos-chrome-log.service \
            tools/inspect-chrome-minidumps.py; do
    curl -fsSL --proto '=https' --proto-redir '=https' --retry 2 \
        "https://raw.githubusercontent.com/imranbru99/DevOS/$rev/$path" -o "${path##*/}"
done
sha256sum -c - <<'HASH'
f50efdc838ffee43d404798f73d8500dc3b693e8947486163eb771e54913ece9  devos-chrome-log
288a528feca0ec58487957192fc4d400c473143dd0983231152a6a262f25f4f8  devos-chrome-log.service
aaaf913b6d0a6951e361722e03917fed092926ba5c0df4a8671766467870e4a9  inspect-chrome-minidumps.py
HASH
sudo install -m755 devos-chrome-log /usr/local/bin/devos-chrome-log
sudo install -m755 inspect-chrome-minidumps.py /usr/local/bin/devos-chrome-dumps
sudo install -m644 devos-chrome-log.service /etc/systemd/system/devos-chrome-log.service
sudo systemctl daemon-reload
sudo systemctl enable devos-chrome-log.service
sudo systemctl restart devos-chrome-log.service
sleep 2
systemctl is-active devos-chrome-log.service
sudo /usr/local/bin/devos-chrome-log report
