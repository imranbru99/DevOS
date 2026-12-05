#!/usr/bin/env python3
"""Check packaged ELF files against dpkg metadata before shipping a cached rootfs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def mismatches(root):
    root = Path(root)
    problems = []
    manifests = sorted((root / 'var/lib/dpkg/info').glob('*.md5sums'))
    if not manifests:
        raise ValueError('No dpkg checksum manifests found')
    for manifest in manifests:
        package = manifest.name.removesuffix('.md5sums')
        for line in manifest.read_text(errors='strict').splitlines():
            fields = line.split(None, 1)
            if len(fields) != 2:
                continue
            expected, relative = fields
            relative = relative.lstrip()
            if not relative.startswith(('usr/bin/', 'usr/sbin/', 'usr/lib/', 'bin/', 'sbin/', 'lib/')):
                continue
            path = root / relative
            qt_library = path.name.startswith('libQt6') and '.so.6' in path.name
            if path.is_symlink() or not path.is_file():
                if qt_library:
                    problems.append({'package': package, 'path': relative, 'expected': expected,
                                     'actual': 'missing or not a regular file'})
                continue
            with path.open('rb') as stream:
                if stream.read(4) != b'\x7fELF':
                    if not qt_library:
                        continue  # branding intentionally modifies some text scripts
                stream.seek(0)
                actual = hashlib.file_digest(stream, 'md5').hexdigest()
            if actual != expected:
                problems.append({'package': package, 'path': relative,
                                 'expected': expected, 'actual': actual})
    return problems


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument('--packages', action='store_true', help='print affected package names for trusted APT repair')
    mode.add_argument('--desktop', action='store_true', help='also verify that Konsole loads the desktop Qt libraries')
    args = parser.parse_args()
    problems = mismatches(args.root)
    if args.packages:
        print('\n'.join(sorted({p['package'] for p in problems})))
        return 0
    print(json.dumps({'valid': not problems, 'mismatches': problems}, indent=2))
    if not problems and args.desktop:
        print('Checking the Konsole Qt runtime...', flush=True)
        subprocess.run(['chroot', args.root, '/usr/bin/env', '-i', 'PATH=/usr/bin:/bin',
                        'HOME=/root', 'QT_QPA_PLATFORM=offscreen', 'LD_BIND_NOW=1',
                        '/usr/bin/konsole', '--version'], check=True, timeout=30)
    return int(bool(problems))


if __name__ == '__main__':
    raise SystemExit(main())
