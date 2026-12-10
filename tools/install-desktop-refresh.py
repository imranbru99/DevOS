#!/usr/bin/env python3
"""Restore Plasma's desktop right-click Refresh action without replacing QML."""
from datetime import datetime
import os
from pathlib import Path
import re
import shutil
import stat
import tempfile


TARGET = Path("/usr/share/plasma/plasmoids/org.kde.desktopcontainment/contents/ui/FolderViewLayer.qml")
BACKUP_DIR = Path("/var/lib/devos/desktop-refresh")
SHARED_ACTIONS = re.compile(
    r"(?m)^([ \t]*property[ \t]+var[ \t]+sharedActions[ \t]*:[ \t]*\[)([^\]]*)(\])"
)


def main():
    if os.geteuid() != 0:
        raise SystemExit("Run with sudo: sudo python3 install-desktop-refresh.py")
    if TARGET.is_symlink() or not TARGET.is_file():
        raise SystemExit(f"Plasma desktop QML file is missing or unsafe: {TARGET}")

    original = TARGET.read_bytes()
    try:
        source = original.decode("utf-8")
    except UnicodeError as error:
        raise SystemExit(f"Cannot read Plasma QML as UTF-8: {error}")
    match = SHARED_ACTIONS.search(source)
    if not match:
        raise SystemExit("Could not find Plasma's sharedActions list; no file was changed.")
    actions = re.findall(r"['\"]([^'\"]+)['\"]", match.group(2))
    if "refresh" in actions:
        print("Desktop right-click Refresh is already enabled; nothing changed.")
        return 0

    updated = (source[:match.start()] + match.group(1) + '"refresh", '
               + match.group(2).lstrip() + match.group(3) + source[match.end():]).encode("utf-8")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
    os.chmod(BACKUP_DIR, 0o700)
    backup = BACKUP_DIR / f"FolderViewLayer.qml.{datetime.now().strftime('%Y%m%d-%H%M%S')}.bak"
    shutil.copy2(TARGET, backup)
    os.chmod(backup, 0o600)

    metadata = TARGET.stat()
    fd, temporary = tempfile.mkstemp(prefix=".FolderViewLayer.qml.", dir=TARGET.parent)
    try:
        with os.fdopen(fd, "wb") as output:
            output.write(updated)
            output.flush()
            os.fsync(output.fileno())
        os.chown(temporary, metadata.st_uid, metadata.st_gid)
        os.chmod(temporary, stat.S_IMODE(metadata.st_mode))
        os.replace(temporary, TARGET)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)

    print("Desktop right-click Refresh restored.")
    print(f"Backup: {backup}")
    print("Sign out and back in to reload Plasma's desktop QML.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
