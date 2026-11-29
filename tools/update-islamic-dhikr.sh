#!/usr/bin/env bash
# Install the hourly dhikr feature while preserving the user's Islamic settings.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid Git revision' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user; sudo is requested only for installation.' >&2; exit 1; fi
target=/usr/local/share/devos/components/islamic
if [ ! -f "$target/prayer_times.py" ]; then echo 'DevOS Islamic is not installed.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-dhikr-update.XXXXXX)"
trap 'rm -rf -- "$work"' EXIT
for file in dhikr.py notifier.py islamic_app.py; do
    curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/islamic/${file}" -o "$work/$file"
    /usr/bin/python3 -m py_compile "$work/$file"
done
PYTHONPATH="$work:$target" /usr/bin/python3 -c 'import dhikr, notifier; assert len(dhikr.DHIKR) >= 32; assert len(dhikr.HOURLY_DHIKR) >= 16; assert notifier.DEFAULTS["hourly_dhikr"]'
# Install the new dependency before either consumer, avoiding mismatched modules.
sudo install -m 0644 "$work/dhikr.py" "$target/dhikr.py"
sudo install -m 0644 "$work/notifier.py" "$target/notifier.py"
sudo install -m 0644 "$work/islamic_app.py" "$target/islamic_app.py"
PYTHONPATH="$target" /usr/bin/python3 -c 'import dhikr, notifier; print("Library:", len(dhikr.DHIKR), "entries;", len(dhikr.HOURLY_DHIKR), "in hourly rotation"); s=notifier.load_settings(); notifier.save_settings(s); print("Hourly dhikr:", "on" if s["hourly_dhikr"] else "off"); print("Quiet hours:", s["dhikr_quiet_start"], "to", s["dhikr_quiet_end"])'
if systemctl --user is-active --quiet devos-islamic.service; then
    systemctl --user restart devos-islamic.service
else
    echo 'Reminder service is off. Turn on DevOS Islamic when you want reminders.'
fi
printf '\nInstalled the expanded dhikr and dua library with Arabic speech and translations.\nReopen DevOS Islamic > Settings > Hourly dhikr > Preview & listen.\n'
