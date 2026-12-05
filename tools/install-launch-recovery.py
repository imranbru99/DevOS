#!/usr/bin/env python3
"""Install the DevOS launch recovery hotfix from a verified checkout."""

import fcntl
import os
from pathlib import Path
import subprocess
import sys
import tempfile


OLD_CHECK = (
    '        sim = subprocess.run(["apt-get", "-s", "purge"] + pkgs, '
    'capture_output=True, text=True).stdout\n'
    '        hits = removal_hits_protected(sim)\n'
)


def patched_features(installed, source):
    start = source.index('    if pkgs:\n', source.index('def remove_feature('))
    end = source.index('        if hits:\n', start)
    replacement = source[start + len('    if pkgs:\n'):end]
    if installed.count(replacement) == 1:
        return installed
    if installed.count(OLD_CHECK) != 1:
        raise ValueError('This installation has a different Features removal check. No files were changed.')
    return installed.replace(OLD_CHECK, replacement, 1)


def atomic_write(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.devos-hotfix-', dir=path.parent) as temporary:
        staged = Path(temporary) / path.name
        staged.write_bytes(data)
        staged.chmod(mode)
        staged.replace(path)


def install(root, source):
    features = root / 'usr/local/share/devos/components/features/features_cli.py'
    report = root / 'usr/local/bin/devos-incident-report'
    journal = root / 'etc/systemd/journald.conf.d/60-devos-launch-recovery.conf'
    for path in (features, report, journal):
        if path.resolve() != path:
            raise ValueError(f'Unexpected symbolic link at {path}; no files were changed.')

    updated = patched_features(features.read_text(encoding='utf-8'),
                               (source / 'components/features/features_cli.py').read_text(encoding='utf-8'))
    compile(updated, str(features), 'exec')
    collector = (source / 'tools/collect-session-report.sh').read_bytes()
    if not collector.startswith(b'#!/usr/bin/env bash\n'):
        raise ValueError('The incident collector must be checked out with Linux line endings.')
    updates = [(features, updated.encode(), 0o644), (report, collector, 0o755),
               (journal, b'[Journal]\nStorage=persistent\n', 0o644)]
    changes = []
    for path, data, mode in updates:
        previous = (path.read_bytes(), path.stat().st_mode & 0o777) if path.exists() else None
        if previous != (data, mode):
            changes.append((path, data, mode, previous))
    if not changes:
        return None

    state = root / 'var/lib/DevOS/launch-recovery'
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    backup = Path(tempfile.mkdtemp(prefix='backup-', dir=state))
    for path, _, _, previous in changes:
        if previous is not None:
            atomic_write(backup / path.relative_to(root), *previous)
    applied = []
    try:
        for path, data, mode, previous in changes:
            atomic_write(path, data, mode)
            applied.append((path, previous))
    except OSError:
        for path, previous in reversed(applied):
            if previous is None:
                path.unlink()
            else:
                atomic_write(path, *previous)
        raise
    return backup


def main():
    if os.geteuid() != 0:
        raise SystemExit('Run this installer with sudo from the verified DevOS checkout.')
    source = Path(__file__).resolve().parents[1]
    with Path('/run/lock/devos-launch-recovery.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        backup = install(Path('/'), source)
        if backup is not None:
            print(f'Launch recovery files installed. Backup: {backup}', flush=True)
        subprocess.run(['systemctl', 'restart', 'systemd-journald.service'], check=True)
        subprocess.run(['journalctl', '--flush'], check=True)
    print('Launch recovery is ready. Run devos-incident-report as your desktop user.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'DevOS launch recovery: {error}')
