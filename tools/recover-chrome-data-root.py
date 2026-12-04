#!/usr/bin/env python3
"""Stage all Chrome profiles in a fresh shared data root; explicitly activate or undo."""
import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import uuid

CACHES = {'Cache', 'Code Cache', 'GPUCache', 'ShaderCache',
          'GrShaderCache', 'DawnGraphiteCache', 'DawnWebGPUCache'}


def save(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix='.chrome-recovery-')
    try:
        with os.fdopen(fd, 'w') as stream:
            json.dump(data, stream, indent=2)
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def prepare(source, manifest):
    previous = None
    if manifest.exists():
        previous = json.loads(manifest.read_text())
        if previous.get('status') != 'rolled-back':
            raise ValueError('An existing recovery plan must be resolved before preparing another.')
    source = Path(source)
    if source.is_symlink() or not source.is_dir():
        raise ValueError('Chrome data root must be an existing real directory.')
    source = source.resolve()
    state = json.loads((source/'Local State').read_text())
    keys = set(state.get('profile', {}).get('info_cache', {}))
    keys.update(p.name for p in source.iterdir()
                if p.is_dir() and (p.name == 'Default' or re.fullmatch(r'Profile \d+', p.name)))
    profiles = []
    for key in sorted(keys):
        if not isinstance(key, str) or key in {'.', '..'} or '/' in key or '\\' in key:
            raise ValueError('Unsafe profile directory in Local State.')
        path = source/key
        if path.is_symlink(): raise ValueError('Linked profile directories require manual review.')
        if path.is_dir(): profiles.append(key)
    if not profiles: raise ValueError('No existing profiles found; nothing changed.')
    if previous is not None:
        # Rollback retains the trial directory. Keep its location discoverable
        # when the current-plan file is replaced by a subsequent recovery.
        history = manifest.with_name(manifest.stem+'-history')
        history.mkdir(parents=True, exist_ok=True, mode=0o700)
        save(history/(uuid.uuid4().hex+'.json'), previous)
    candidate = Path(tempfile.mkdtemp(prefix=source.name+'-recovery-', dir=source.parent))
    info = {'source': str(source), 'candidate': str(candidate),
            'backup': str(candidate.with_name(candidate.name+'-original')),
            'retained': str(candidate.with_name(candidate.name+'-after-rollback')),
            'profiles': profiles, 'status': 'copying'}
    save(manifest, info)
    shutil.copy2(source/'Local State', candidate/'Local State')
    # Keep preferences, cookies, history, logins and extension data in every profile.
    # Shared root components/experiments/models are deliberately not copied.
    for key in profiles:
        shutil.copytree(source/key, candidate/key, symlinks=True,
                        ignore=lambda folder, names: CACHES.intersection(names))
    info['status'] = 'prepared'
    save(manifest, info)
    return info


def paths(info):
    source, candidate, backup, retained = [Path(info[k]) for k in ('source', 'candidate', 'backup', 'retained')]
    if any(p.is_symlink() for p in (source, candidate, backup, retained)):
        raise ValueError('Refusing linked recovery paths.')
    if len({str(p.absolute()) for p in (source, candidate, backup, retained)}) != 4:
        raise ValueError('Recovery paths must be distinct.')
    if any(p.parent.resolve() != source.parent.resolve() for p in (candidate, backup, retained)):
        raise ValueError('Recovery paths must share the original parent directory.')
    return source, candidate, backup, retained


def activate(manifest):
    info = json.loads(manifest.read_text())
    source, candidate, backup, _ = paths(info)
    if info['status'] != 'prepared' or not source.is_dir() or not candidate.is_dir() or backup.exists():
        raise ValueError('Recovery is not ready for activation.')
    for key in info['profiles']:
        if not (candidate/key).is_dir(): raise ValueError('A copied profile is missing.')
    source.rename(backup)
    try:
        candidate.rename(source)
    except BaseException:
        backup.rename(source)
        raise
    info['status'] = 'active'
    save(manifest, info)
    return info


def rollback(manifest):
    info = json.loads(manifest.read_text())
    source, _, backup, retained = paths(info)
    if info['status'] != 'active' or not source.is_dir() or not backup.is_dir() or retained.exists():
        raise ValueError('No active recovery to undo.')
    source.rename(retained)
    try:
        backup.rename(source)
    except BaseException:
        retained.rename(source)
        raise
    info['status'] = 'rolled-back'
    save(manifest, info)
    return info


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('prepare', 'test', 'activate', 'rollback'))
    args = parser.parse_args()
    if os.geteuid() == 0: raise SystemExit('Run as your desktop user, without sudo.')
    if subprocess.run(['pgrep', '-x', 'chrome'], stdout=subprocess.DEVNULL).returncode == 0:
        raise SystemExit('Close all Chrome windows normally first. No processes were stopped.')
    manifest = Path(os.environ.get('XDG_STATE_HOME') or Path.home()/'.local/state')/'devos/chrome-root-recovery.json'
    source = Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'google-chrome'
    if args.action == 'prepare':
        if manifest.exists() and json.loads(manifest.read_text()).get('status') != 'rolled-back':
            raise SystemExit('An existing recovery plan is present. Use test/activate/rollback; no new copy made.')
        info = prepare(source, manifest)
        print('Copied profiles:', ', '.join(info['profiles']))
        print('Original data unchanged. Run this script with test next.')
    elif args.action == 'test':
        info = json.loads(manifest.read_text())
        if info['status'] != 'prepared': raise SystemExit('Prepare a copy first.')
        _, candidate, _, _ = paths(info)
        print('Test Settings and websites, then close normally. Activate only if stable.', flush=True)
        code = subprocess.run(['/opt/google/chrome/chrome', '--user-data-dir='+str(candidate),
                               '--profile-directory=Default', '--ozone-platform=x11',
                               '--disable-sync', '--disable-extensions', '--disable-gpu',
                               '--no-first-run', 'chrome://settings/']).returncode
        print('Chrome test exit:', code, '(zero alone does not prove stability)')
        # Preserve failure for shell callers (including `test && activate`).
        # subprocess reports signal termination as negative signal numbers.
        return 128 - code if code < 0 else code
    else:
        info = activate(manifest) if args.action == 'activate' else rollback(manifest)
        print('Status:', info['status'])
        print('Original backup:', info['backup'])
        print('No desktop launchers changed; the standard Chrome data path is retained.')


if __name__ == '__main__':
    raise SystemExit(main())
