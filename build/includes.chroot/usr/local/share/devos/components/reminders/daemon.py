#!/usr/bin/env python3
"""Background daemon for DevOS Reminders (runs via devos-reminders.service).

Polls ~/.local/share/devos/reminders/reminders.json once per second with
negligible CPU usage, fires due reminders exactly once, sends a desktop
notification, and opens the floating alert popup with chime + voice.
"""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

HERE = Path(__file__).resolve().parent
COMPONENTS_DIR = HERE.parent
if str(COMPONENTS_DIR) not in sys.path:
    sys.path.insert(0, str(COMPONENTS_DIR))

from reminders import audio  # noqa: E402
from reminders import store  # noqa: E402

_STOP = False


def _handle_stop(_signum, _frame):
    global _STOP
    _STOP = True


def _launcher_command(reminder_id: str) -> list[str]:
    binary = shutil.which("devos-reminders")
    if binary:
        return [binary, "--alert", reminder_id]
    return [sys.executable, str(HERE / "app.py"), "--alert", reminder_id]


def _has_graphical_session() -> bool:
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def _send_desktop_notification(item: store.ReminderItem) -> None:
    notifier = shutil.which("notify-send")
    if not notifier:
        return
    due_label = time.strftime("%I:%M %p", time.localtime(item.due_at)).lstrip("0")
    try:
        subprocess.Popen(
            [
                notifier,
                "-a", "Reminders • DevOS",
                "-i", "devos-reminders",
                "-u", "critical",
                f"Reminder • {due_label}",
                item.title,
            ],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError:
        pass


def trigger_reminder(item: store.ReminderItem, *, path: Path | str | None = None) -> bool:
    """Fire one due reminder via floating alert popup (or headless audio fallback)."""
    _send_desktop_notification(item)
    if _has_graphical_session():
        cmd = _launcher_command(item.id)
        if path is not None:
            cmd.extend(["--store", str(path)])
        try:
            subprocess.Popen(
                cmd,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
            return True
        except OSError:
            pass
    audio.play_alert_async(item.title, sound=item.sound, speak=item.speak)
    return True


def poll_once(now: float | None = None, path: Path | str | None = None) -> list[store.ReminderItem]:
    due = store.claim_due_reminders(now=now, path=path)
    for item in due:
        trigger_reminder(item, path=path)
    return due


def run_daemon(poll_interval: float = 1.0, path: Path | str | None = None) -> int:
    signal.signal(signal.SIGTERM, _handle_stop)
    signal.signal(signal.SIGINT, _handle_stop)
    interval = max(0.25, float(poll_interval))
    while not _STOP:
        try:
            poll_once(path=path)
        except Exception as exc:
            print(f"devos-reminders daemon error: {exc}", file=sys.stderr, flush=True)
        time.sleep(interval)
    return 0


if __name__ == "__main__":
    raise SystemExit(run_daemon())
