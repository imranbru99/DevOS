#!/usr/bin/env bash
# Apply Photos wheel-zoom preferences without closing or changing any images.
set -euo pipefail
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user, without sudo.' >&2; exit 1; fi
if pgrep -u "$(id -u)" -x gwenview >/dev/null 2>&1; then
    echo 'Save any image edits and close all Photos/Gwenview windows normally, then run this command again.' >&2
    exit 1
fi
writer="$(command -v kwriteconfig6 || command -v kwriteconfig5 || true)"
if [ -z "$writer" ]; then echo 'KDE configuration writer is missing.' >&2; exit 1; fi
# KConfig merges only this key, preserving every other preference and section.
sudo "$writer" --file /etc/xdg/gwenviewrc --group ImageView --key MouseWheelBehavior --type int 2
"$writer" --file gwenviewrc --group ImageView --key MouseWheelBehavior --type int 2
echo 'Photos wheel zoom enabled. Reopen a picture and turn the wheel over the image. The thumbnail strip still scrolls normally.'
