#!/usr/bin/env bash
# Install the hourly dhikr feature while preserving the user's Islamic settings.
set -euo pipefail
revision="${1:?Pass the published Git revision}"
case "$revision" in *[!a-zA-Z0-9._/-]*) echo 'Invalid Git revision' >&2; exit 2 ;; esac
mark_read="${2:-}"
case "$mark_read" in ''|--daily-read-today) ;; *) echo 'Unknown option' >&2; exit 2 ;; esac
if [ "$(id -u)" -eq 0 ]; then echo 'Run as your desktop user; sudo is requested only for installation.' >&2; exit 1; fi
target=/usr/local/share/devos/components/islamic
if [ ! -f "$target/prayer_times.py" ]; then echo 'DevOS Islamic is not installed.' >&2; exit 1; fi
work="$(mktemp -d /tmp/devos-dhikr-update.XXXXXX)"
was_active=0
resume=0
cleanup() {
    if [ "$resume" -eq 1 ]; then systemctl --user start devos-islamic.service || true; fi
    rm -rf -- "$work"
}
trap cleanup EXIT
for file in dhikr.py notifier.py islamic_app.py; do
    curl -fLsS "https://raw.githubusercontent.com/imranbru99/DevOS/${revision}/components/islamic/${file}" -o "$work/$file"
    /usr/bin/python3 -m py_compile "$work/$file"
done
PYTHONPATH="$work:$target" /usr/bin/python3 -c 'import dhikr, notifier; assert len(dhikr.DHIKR) >= 40; assert len(dhikr.HOURLY_DHIKR) >= 24; assert notifier.DEFAULTS["hourly_dhikr"]'
if systemctl --user is-active --quiet devos-islamic.service; then
    was_active=1
    systemctl --user stop devos-islamic.service
    resume=1
fi
# Install the new dependency before either consumer, avoiding mismatched modules.
sudo install -m 0644 "$work/dhikr.py" "$target/dhikr.py"
sudo install -m 0644 "$work/notifier.py" "$target/notifier.py"
sudo install -m 0644 "$work/islamic_app.py" "$target/islamic_app.py"
PYTHONPATH="$target" /usr/bin/python3 -c 'import dhikr, notifier; print("Library:", len(dhikr.DHIKR), "entries;", len(dhikr.HOURLY_DHIKR), "in hourly rotation"); s=notifier.load_settings(); notifier.save_settings(s); print("Hourly dhikr:", "on" if s["hourly_dhikr"] else "off"); print("Quiet hours:", (s["dhikr_quiet_start"] + " to " + s["dhikr_quiet_end"]) if s["dhikr_quiet_enabled"] else "off (all-day reminders)")'
if [ "$mark_read" = --daily-read-today ]; then
    PYTHONPATH="$target" /usr/bin/python3 - <<'PY'
import datetime as dt
import notifier as n
settings = n.load_settings()
now = dt.datetime.now(dt.timezone.utc)
local = now.astimezone(n.pt.resolve_location(settings)['tz'])
fired = n.prune_fired(n.load_fired(), now)
fired.update(n.Event(local, kind).key for kind in ('ayah', 'hadith'))
if not n.save_fired(fired):
    raise SystemExit('Could not save daily reading history; check disk space and state permissions.')
print("Marked today's already-heard ayah and hadith as delivered; tomorrow remains scheduled.")
PY
fi
if [ "$was_active" -eq 1 ]; then
    systemctl --user start devos-islamic.service
    resume=0
else
    echo 'Reminder service is off. Turn on DevOS Islamic when you want reminders.'
fi
printf '\nInstalled rotating hourly dhikr and persistent once-per-day readings.\nReopen DevOS Islamic > Settings > Hourly dhikr > Preview & listen.\n'
