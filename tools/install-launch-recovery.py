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


def without_legacy_binary_branding(script):
    if b'def patch_phrases(' not in script:
        return script
    marker = b'# About this PC rows are compiled into the settings module.'
    if script.count(marker) != 1 or script.count(b'def patch_phrases(') != 1:
        raise ValueError('The legacy branding helper has an unexpected binary-patching block.')
    start = script.index(marker)
    end = script.index(b'\nPY\n', start)
    if b'patch_phrases(os.path.join(dirpath, name))' not in script[start:end]:
        raise ValueError('The legacy branding helper could not be patched safely.')
    return script[:start] + script[end + 1:]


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
    branding = root / 'usr/local/sbin/devos-debrand-desktop'
    runtime_files = {
        'usr/local/bin/devos-desktop-health': 0o755,
        'etc/systemd/system/devos-desktop-health.service': 0o644,
        'etc/systemd/system/devos-desktop-health.timer': 0o644,
        'etc/apt/apt.conf.d/99zz-devos-desktop-health': 0o644,
    }
    for path in (features, report, journal, branding, *(root / name for name in runtime_files)):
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
    overlay = source / 'build/includes.chroot'
    updates.extend((root / name, (overlay / name).read_bytes(), mode)
                   for name, mode in runtime_files.items())
    if branding.exists():
        current_branding = branding.read_bytes()
        patched_branding = without_legacy_binary_branding(current_branding)
        if patched_branding != current_branding:
            updates.append((branding, patched_branding, branding.stat().st_mode & 0o777))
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
        subprocess.run(['systemctl', 'daemon-reload'], check=True)
        subprocess.run(['systemctl', 'enable', '--now', 'devos-desktop-health.timer'], check=True)
    print('Launch protection is ready. Run devos-desktop-health to check the Qt runtime now.')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f'DevOS launch recovery: {error}')
