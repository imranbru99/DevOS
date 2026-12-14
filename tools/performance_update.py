"""Build a standalone, reversible DevOS performance update with python3 tools/performance_update.py."""
import argparse
import difflib
import json
import os
from pathlib import Path
import subprocess
import sys
import zipfile

BASE = "7fca59831101698204c5252985d3e6a2c7dd6f12"
TARGETS = ("components/optimizer/optimizer.py", "components/taskman/taskman.py",
           "components/ai-core/server.py")
STATE = "var/lib/devos-performance-1"


def build():
    root = Path(__file__).resolve().parents[1]
    edits = {}
    for name in TARGETS:
        old = subprocess.check_output(["git", "show", BASE + ":" + name], cwd=root).decode().splitlines(True)
        new = (root / name).read_text(encoding="utf-8").splitlines(True)
        edits[name] = []
        for block in difflib.SequenceMatcher(None, old, new, autojunk=False).get_grouped_opcodes(4):
            before = "".join(old[block[0][1]:block[-1][2]])
            after = "".join(new[block[0][3]:block[-1][4]])
            edits[name].append((before, after))
    path = root / "out/devos-performance.pyz"
    path.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.write(__file__, "__main__.py")
        archive.write(root / "components/updater/updater.py", "updater.py")
        archive.writestr("edits.json", json.dumps(edits))
    print(path)


def patched(original, name, edits):
    source = original
    for before, after in edits[name]:
        if source.count(after) == 1:
            continue
        if source.count(before) != 1:
            raise ValueError(f"Incompatible installed version of {name}. No files changed.")
        source = source.replace(before, after, 1)
    compile(source, name, "exec")
    return source


def prepare(root, edits, updater):
    files = {}
    for name in TARGETS:
        target = updater.safe_target(root, updater.destination(name))
        original = target.read_text(encoding="utf-8")
        source = patched(original, name, edits)
        if source != original:
            files[name] = (source.encode(), target.stat().st_mode & 0o111)
    return files


def run(root, edits, updater, action):
    manifest = {"version": "performance-1", "ubuntu_series": ["24.04", "26.04"]}
    if updater.ubuntu_series(root) not in manifest["ubuntu_series"]:
        raise ValueError("Requires DevOS based on Ubuntu 24.04 or 26.04.")
    updater.STATE = STATE
    state = updater.safe_target(root, STATE)
    if action == "rollback":
        for name in TARGETS:
            rel = updater.destination(name)
            backup = state / "rollback" / rel
            if backup.exists():
                expected = patched(backup.read_text(encoding="utf-8"), name, edits)
                if updater.safe_target(root, rel).read_bytes() != expected.encode():
                    raise ValueError("Installed components changed. Refusing rollback.")
        updater.rollback(root)
        return "Previous files restored. Restart DevOS when ready."
    files = prepare(root, edits, updater)
    if not files:
        return "Performance changes already present."
    if (state / "rollback").exists():
        raise ValueError("A previous performance backup exists. Refusing to overwrite it.")
    if action == "check":
        return "Compatible. Ready to update " + ", ".join(files)
    updater.install(root, manifest, files, refresh_desktop=False)
    return "Installed with a rollback backup. Save your work and restart DevOS when ready."


def main():
    import fcntl
    import updater
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=("check", "install", "rollback"))
    action = parser.parse_args().action
    root = Path("/")
    with zipfile.ZipFile(sys.argv[0]) as archive:
        edits = json.loads(archive.read("edits.json"))
    if action == "check":
        print(run(root, edits, updater, action))
        return
    if os.geteuid():
        raise ValueError("Run install or rollback with sudo.")
    state = updater.safe_target(root, updater.STATE)
    state.mkdir(parents=True, exist_ok=True)
    with (state / "update.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        print(run(root, edits, updater, action))


if __name__ == "__main__":
    try:
        if zipfile.is_zipfile(sys.argv[0]):
            main()
        else:
            build()
    except (OSError, ValueError, SyntaxError) as error:
        sys.exit(str(error))
