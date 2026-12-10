"""Atomic persistent storage for DevOS Reminders.

Reminders live in ~/.local/share/devos/reminders/reminders.json so the
background systemd service and the GUI stay in sync even across restarts.
"""
from __future__ import annotations

from calendar import monthrange
from dataclasses import asdict, dataclass, replace
from datetime import datetime
import json
import math
import os
from pathlib import Path
import tempfile
import time
import uuid

try:
    import fcntl
except ImportError:  # pragma: no cover - Windows test host
    fcntl = None  # type: ignore

MAX_TITLE_LEN = 180
DEFAULT_SOUND = "aurora"
SOUNDS = ("aurora", "crystal", "soft", "focus")


@dataclass
class ReminderItem:
    id: str
    title: str
    due_at: float
    created_at: float
    duration_minutes: int
    status: str = "pending"  # pending | fired | dismissed
    sound: str = DEFAULT_SOUND
    speak: bool = True
    fired_at: float | None = None
    monthly_anchor: str | None = None

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, raw: dict) -> "ReminderItem | None":
        if not isinstance(raw, dict):
            return None
        rid = str(raw.get("id") or "").strip()
        title = clean_title(str(raw.get("title") or ""))
        if not rid or not title:
            return None
        try:
            due_at = float(raw["due_at"])
            created_at = float(raw.get("created_at") or due_at)
            duration = max(1, int(raw.get("duration_minutes") or 10))
        except (KeyError, TypeError, ValueError):
            return None
        if not math.isfinite(due_at) or not math.isfinite(created_at):
            return None
        status = str(raw.get("status") or "pending").lower()
        if status not in ("pending", "fired", "dismissed"):
            status = "pending"
        sound = str(raw.get("sound") or DEFAULT_SOUND).lower()
        if sound not in SOUNDS:
            sound = DEFAULT_SOUND
        fired_at = raw.get("fired_at")
        try:
            fired_val = float(fired_at) if fired_at is not None else None
        except (TypeError, ValueError):
            fired_val = None
        try:
            anchor = datetime.fromisoformat(raw.get("monthly_anchor") or "")
            monthly_anchor = anchor.isoformat() if anchor.tzinfo is None else None
        except (TypeError, ValueError):
            monthly_anchor = None
        return cls(
            id=rid,
            title=title,
            due_at=due_at,
            created_at=created_at,
            duration_minutes=duration,
            status=status,
            sound=sound,
            speak=bool(raw.get("speak", True)),
            fired_at=fired_val,
            monthly_anchor=monthly_anchor,
        )


def clean_title(title: str) -> str:
    collapsed = " ".join((title or "").split())
    return collapsed[:MAX_TITLE_LEN].strip()


def data_dir() -> Path:
    base = Path(os.environ.get("XDG_DATA_HOME") or (Path.home() / ".local/share"))
    folder = base / "devos/reminders"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def store_path(path: Path | str | None = None) -> Path:
    if path is not None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    return data_dir() / "reminders.json"


def settings_path(path: Path | str | None = None) -> Path:
    if path is not None:
        p = Path(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        return p
    base = Path(os.environ.get("XDG_CONFIG_HOME") or (Path.home() / ".config"))
    folder = base / "devos"
    folder.mkdir(parents=True, exist_ok=True)
    return folder / "reminders-prefs.json"


def load_prefs(path: Path | str | None = None) -> dict:
    p = settings_path(path)
    defaults = {"sound": DEFAULT_SOUND, "speak": True}
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(raw, dict):
            sound = str(raw.get("sound") or DEFAULT_SOUND).lower()
            defaults["sound"] = sound if sound in SOUNDS else DEFAULT_SOUND
            defaults["speak"] = bool(raw.get("speak", True))
    except (OSError, ValueError):
        pass
    return defaults


def save_prefs(sound: str = DEFAULT_SOUND, speak: bool = True, path: Path | str | None = None) -> dict:
    p = settings_path(path)
    chosen_sound = sound if sound in SOUNDS else DEFAULT_SOUND
    data = {"sound": chosen_sound, "speak": bool(speak)}
    _atomic_write_json(p, data)
    return data


def _atomic_write_json(target: Path, payload: object) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".reminders-", dir=str(target.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(tmp, 0o600)
        os.replace(tmp, target)
    finally:
        if os.path.exists(tmp):
            try:
                os.unlink(tmp)
            except OSError:
                pass


class _StoreLock:
    def __init__(self, target: Path):
        self._lock_path = target.with_suffix(target.suffix + ".lock")
        self._fh = None

    def __enter__(self):
        self._lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self._lock_path, "a+", encoding="utf-8")
        if fcntl is not None:
            fcntl.flock(self._fh.fileno(), fcntl.LOCK_EX)
        return self

    def __exit__(self, *_exc):
        if self._fh is not None:
            if fcntl is not None:
                try:
                    fcntl.flock(self._fh.fileno(), fcntl.LOCK_UN)
                except OSError:
                    pass
            try:
                self._fh.close()
            except OSError:
                pass
            self._fh = None


def _read_unlocked(target: Path) -> list[ReminderItem]:
    if not target.is_file():
        return []
    try:
        raw = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    entries = raw.get("reminders") if isinstance(raw, dict) else raw
    if not isinstance(entries, list):
        return []
    items = []
    for entry in entries:
        item = ReminderItem.from_dict(entry)
        if item is not None:
            items.append(item)
    return items


def _write_unlocked(target: Path, items: list[ReminderItem]) -> None:
    _atomic_write_json(target, {"version": 1, "reminders": [i.to_dict() for i in items]})


def list_reminders(path: Path | str | None = None) -> list[ReminderItem]:
    target = store_path(path)
    with _StoreLock(target):
        items = _read_unlocked(target)
    items.sort(key=lambda r: (0 if r.status == "pending" else (1 if r.status == "fired" else 2), r.due_at))
    return items


def get_reminder(reminder_id: str, path: Path | str | None = None) -> ReminderItem | None:
    for item in list_reminders(path):
        if item.id == reminder_id:
            return item
    return None


def add_reminder(
    title: str,
    minutes: int | None = None,
    *,
    due_at: float | None = None,
    monthly: bool = False,
    sound: str = DEFAULT_SOUND,
    speak: bool = True,
    now: float | None = None,
    path: Path | str | None = None,
) -> ReminderItem:
    cleaned = clean_title(title)
    if not cleaned:
        raise ValueError("Enter a reminder title.")
    current = time.time() if now is None else float(now)
    if due_at is not None:
        target_due = float(due_at)
        if not math.isfinite(target_due) or target_due <= current:
            raise ValueError("Reminder time must be in the future.")
        duration = max(1, int(round((target_due - current) / 60.0)))
    else:
        if monthly:
            raise ValueError("Choose a date and time for a monthly reminder.")
        if minutes is None or int(minutes) < 1 or int(minutes) > 1440:
            raise ValueError("Choose a reminder time between 1 and 1440 minutes.")
        duration = int(minutes)
        target_due = current + duration * 60.0

    item = ReminderItem(
        id=uuid.uuid4().hex[:12],
        title=cleaned,
        due_at=target_due,
        created_at=current,
        duration_minutes=duration,
        status="pending",
        sound=sound if sound in SOUNDS else DEFAULT_SOUND,
        speak=bool(speak),
        monthly_anchor=datetime.fromtimestamp(target_due).isoformat() if monthly else None,
    )
    target = store_path(path)
    with _StoreLock(target):
        items = _read_unlocked(target)
        items.append(item)
        _write_unlocked(target, items)
    return item


def _next_monthly_due(anchor: datetime, after: float) -> float:
    current = datetime.fromtimestamp(after)
    month_index = max(anchor.year * 12 + anchor.month - 1, current.year * 12 + current.month - 1)
    while True:
        year, month_zero = divmod(month_index, 12)
        month = month_zero + 1
        day = min(anchor.day, monthrange(year, month)[1])
        candidate = anchor.replace(year=year, month=month, day=day).timestamp()
        if candidate > after:
            return candidate
        month_index += 1


def claim_due_reminders(now: float | None = None, path: Path | str | None = None) -> list[ReminderItem]:
    """Atomically transition due pending reminders to 'fired' and return them."""
    current = time.time() if now is None else float(now)
    target = store_path(path)
    due: list[ReminderItem] = []
    with _StoreLock(target):
        items = _read_unlocked(target)
        future = []
        for item in items:
            if item.status == "pending" and item.due_at <= current:
                item.status = "fired"
                item.fired_at = current
                due.append(item)
                if item.monthly_anchor:
                    anchor = datetime.fromisoformat(item.monthly_anchor)
                    next_due = _next_monthly_due(anchor, current)
                    future.append(replace(
                        item, id=uuid.uuid4().hex[:12], due_at=next_due, created_at=current,
                        duration_minutes=max(1, round((next_due - current) / 60)),
                        status="pending", fired_at=None,
                    ))
                    # Snoozing this alert must not create a second monthly schedule.
                    item.monthly_anchor = None
        if due:
            _write_unlocked(target, items + future)
    return due


def postpone_reminder(reminder_id: str, path: Path | str | None = None) -> None:
    target = store_path(path)
    with _StoreLock(target):
        items = _read_unlocked(target)
        for item in items:
            if item.id == reminder_id and item.status == "pending":
                item.due_at += 600
                item.duration_minutes += 10
                _write_unlocked(target, items)
                return


def snooze_reminder(
    reminder_id: str,
    minutes: int = 5,
    *,
    now: float | None = None,
    path: Path | str | None = None,
) -> ReminderItem | None:
    if int(minutes) < 1 or int(minutes) > 1440:
        raise ValueError("Snooze minutes must be between 1 and 1440.")
    current = time.time() if now is None else float(now)
    target = store_path(path)
    updated = None
    with _StoreLock(target):
        items = _read_unlocked(target)
        for item in items:
            if item.id == reminder_id:
                item.status = "pending"
                item.duration_minutes = int(minutes)
                item.due_at = current + int(minutes) * 60.0
                item.fired_at = None
                updated = item
                break
        if updated is not None:
            _write_unlocked(target, items)
    return updated


def dismiss_reminder(reminder_id: str, path: Path | str | None = None) -> bool:
    target = store_path(path)
    with _StoreLock(target):
        items = _read_unlocked(target)
        changed = False
        for item in items:
            if item.id == reminder_id and item.status != "dismissed":
                item.status = "dismissed"
                changed = True
                break
        if changed:
            _write_unlocked(target, items)
        return changed


def delete_reminder(reminder_id: str, path: Path | str | None = None) -> bool:
    target = store_path(path)
    with _StoreLock(target):
        items = _read_unlocked(target)
        kept = [item for item in items if item.id != reminder_id]
        if len(kept) == len(items):
            return False
        _write_unlocked(target, kept)
        return True


def clear_completed(path: Path | str | None = None) -> int:
    target = store_path(path)
    with _StoreLock(target):
        items = _read_unlocked(target)
        kept = [item for item in items if item.status == "pending"]
        removed = len(items) - len(kept)
        if removed:
            _write_unlocked(target, kept)
        return removed


def format_remaining(seconds: float) -> str:
    total = max(0, int(round(seconds)))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    if hours >= 24:
        days, hours = divmod(hours, 24)
        return f"{days}d {hours}h"
    if hours:
        return f"{hours:d}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"
