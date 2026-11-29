#!/usr/bin/env python3
"""Explicit, reversible Chrome graphics selection; never closes the browser."""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

POLICY = Path('etc/opt/chrome/policies/managed/devos-performance.json')
MODE = Path('etc/devos/chrome-graphics-mode')


def atomic_write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix='.chrome-graphics-', dir=path.parent)
    try:
        with os.fdopen(fd, 'wb') as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        os.chmod(temp, 0o644)
        os.replace(temp, path)
    finally:
        if os.path.exists(temp):
            os.unlink(temp)


def set_mode(root, mode):
    if mode not in ('software', 'hardware'):
        raise ValueError('Choose software or hardware.')
    root = Path(root).resolve()
    policy, setting = root/POLICY, root/MODE
    for path in (policy, setting):
        if path.is_symlink() or any(p.is_symlink() for p in path.parents if p != root):
            raise ValueError('Refusing a symlink policy or settings path.')
    original = policy.read_bytes()
    value = json.loads(original)
    if not isinstance(value, dict):
        raise ValueError('The existing Chrome policy must be a JSON object.')
    old_mode = setting.read_bytes() if setting.exists() else None
    value['HardwareAccelerationModeEnabled'] = mode == 'hardware'
    try:
        atomic_write(policy, (json.dumps(value, indent=2)+'\n').encode())
        atomic_write(setting, (mode+'\n').encode())
    except OSError:
        atomic_write(policy, original)
        if old_mode is not None:
            atomic_write(setting, old_mode)
        elif setting.exists():
            setting.unlink()
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', choices=['status', 'software', 'hardware'], nargs='?', default='status')
    args = parser.parse_args(argv)
    try:
        if args.mode != 'status':
            if os.geteuid() != 0:
                raise ValueError('Run mode changes with sudo.')
            set_mode(Path('/'), args.mode)
        policy = json.loads((Path('/')/POLICY).read_text())
        print('Configured graphics policy:', policy.get('HardwareAccelerationModeEnabled', 'browser default'))
        if args.mode != 'status':
            print('Save your browser work, exit all Chrome windows normally, then reopen your profiles.')
            print('The change applies after Chrome fully exits. No browser was closed by this command.')
            if args.mode == 'software':
                print('Test mode: GPU allocations may fall, but CPU use and software graphics memory can rise.')
                print('Undo: sudo /usr/local/bin/devos-chrome-graphics hardware')
        return 0
    except (OSError, ValueError) as error:
        print('Chrome graphics:', error, file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
