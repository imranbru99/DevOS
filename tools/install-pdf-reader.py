#!/usr/bin/env python3
"""Install the app-local PDF Reader preview from an extracted DevOS package."""
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import stat
import subprocess
import tempfile
from datetime import datetime


def branded_desktop(text, hidden=False):
    values = {'Name': 'DevOS PDF Reader', 'GenericName': 'PDF Reader',
              'Exec': '/usr/local/bin/devos-pdf %U', 'Icon': 'devos-pdf'}
    if hidden:
        values['NoDisplay'] = 'true'
    output, active, seen = [], False, set()
    for line in text.splitlines():
        if line.startswith('['):
            if active:
                output.extend(key + '=' + value for key, value in values.items() if key not in seen)
            active = line == '[Desktop Entry]'
        if active:
            key = line.partition('=')[0]
            if key.startswith(('Name[', 'GenericName[')):
                continue
            if key in values:
                line = key + '=' + values[key]
                seen.add(key)
        output.append(line)
    if active:
        output.extend(key + '=' + value for key, value in values.items() if key not in seen)
    return '\n'.join(output) + '\n'


def pdf_default(text):
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if line.strip() == '[Default Applications]'), None)
    entry = 'application/pdf=devos-pdf.desktop;\n'
    if start is None:
        return text.rstrip() + '\n\n[Default Applications]\n' + entry
    end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith('[')), len(lines))
    for i in range(start + 1, end):
        if lines[i].partition('=')[0].strip() == 'application/pdf':
            lines[i] = entry
            return ''.join(lines)
    if end and not lines[end - 1].endswith(('\n', '\r')):
        lines[end - 1] += '\n'
    lines.insert(end, entry)
    return ''.join(lines)


ROLLBACK = '''#!/usr/bin/env python3
import json, pathlib, shutil, subprocess
folder = pathlib.Path(__file__).resolve().parent
for row in reversed(json.loads((folder/'manifest.json').read_text())):
    target = pathlib.Path(row['target'])
    if row['existed']:
        source = folder/row['copy']
        if row['root']:
            subprocess.run(['sudo','install','-D','-m',row['mode'],str(source),str(target)],check=True)
        else:
            target.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(source,target)
    elif target.exists():
        if row['root']:
            subprocess.run(['sudo','rm','--',str(target)],check=True)
        else:
            target.unlink()
print('Previous PDF launcher and associations restored. Reopen the reader.')
'''


def main():
    if os.geteuid() == 0:
        raise SystemExit('Run as your desktop user; installation requests sudo.')
    folder = Path(__file__).resolve().parent
    for name, digest in json.loads((folder / 'checksums.json').read_text()).items():
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != digest:
            raise SystemExit('Package checksum failed: ' + name)
    if not Path('/usr/bin/okular').is_file():
        raise SystemExit('Install Okular first: sudo apt-get install okular')
    libraries = subprocess.run(['ldd', '/usr/bin/okular'], capture_output=True, text=True, check=True).stdout
    if 'libQt6Core' not in libraries:
        raise SystemExit('This preview requires Qt6 Okular. No DevOS files were installed.')
    ready = (shutil.which('c++') and shutil.which('pkg-config')
             and Path('/usr/lib/qt6/libexec/moc').is_file())
    if not ready or subprocess.run(['pkg-config', '--exists', 'Qt6Widgets']).returncode:
        subprocess.run(['sudo', 'apt-get', 'install', '-y', '--no-install-recommends',
                        'g++', 'pkg-config', 'qt6-base-dev', 'qt6-base-dev-tools'], check=True)
    home = Path.home()
    data = Path(os.environ.get('XDG_DATA_HOME') or home / '.local/share')
    config = Path(os.environ.get('XDG_CONFIG_HOME') or home / '.config')
    if not data.is_absolute() or not config.is_absolute():
        raise SystemExit('XDG paths must be absolute.')
    backup = home / '.local/state/devos' / ('pdf-reader-backup-' + datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + str(os.getpid()))
    with tempfile.TemporaryDirectory(prefix='devos-pdf-') as temporary:
        work = Path(temporary)
        subprocess.run(['bash', str(folder / 'files/devos-build-pdf-ui'),
                        str(folder / 'files'), str(work / 'generic')], check=True)
        plans = [
            (folder / 'files/devos-pdf', Path('/usr/local/bin/devos-pdf'), 0o755, True),
            (work / 'generic/libdevospdf.so', Path('/usr/local/lib/devos/pdf-plugins/generic/libdevospdf.so'), 0o644, True),
            (folder / 'files/devos-pdf.svg', Path('/usr/share/icons/hicolor/scalable/apps/devos-pdf.svg'), 0o644, True),
            (folder / 'files/devos-pdf.desktop', Path('/usr/share/applications/devos-pdf.desktop'), 0o644, True),
        ]
        desktop = (folder / 'files/devos-pdf.desktop').read_text()
        for index, target in enumerate((data / 'applications/devos-pdf.desktop',
                                        data / 'applications/org.kde.okular.desktop', home / 'Desktop/pdf.desktop')):
            if index == 2 and not target.exists():
                continue
            original = target if target.exists() else Path('/usr/share/applications/org.kde.okular.desktop')
            text = original.read_text() if index == 1 and original.exists() else desktop
            staged = work / ('desktop-' + str(index))
            staged.write_text(branded_desktop(text, hidden=index == 1))
            plans.append((staged, target, 0o644, False))
        mime = config / 'mimeapps.list'
        staged = work / 'mimeapps.list'
        staged.write_text(pdf_default(mime.read_text() if mime.exists() else ''))
        plans.append((staged, mime, stat.S_IMODE(mime.stat().st_mode) if mime.exists() else 0o644, False))
        friendly = Path('/usr/local/share/devos/components/app_friendly_names.py')
        if friendly.is_file():
            text = friendly.read_text()
            updated = text.replace('("PDF Viewer", "application-pdf", "Document Viewer")',
                                   '("DevOS PDF Reader", "devos-pdf", "PDF Reader")')
            if text != updated:
                compile(updated, str(friendly), 'exec')
                staged = work / 'app_friendly_names.py'
                staged.write_text(updated)
                plans.append((staged, friendly, stat.S_IMODE(friendly.stat().st_mode), True))
        if any(target.is_symlink() for _, target, _, _ in plans):
            raise SystemExit('A target is a custom symlink. No DevOS files were installed.')
        backup.mkdir(parents=True, mode=0o700)
        rows = []
        for index, (_, target, _, root) in enumerate(plans):
            row = dict(target=str(target), root=root, existed=target.exists(), copy=str(index))
            if target.exists():
                shutil.copy2(target, backup / str(index))
                row['mode'] = format(stat.S_IMODE(target.stat().st_mode), '04o')
            rows.append(row)
        (backup / 'manifest.json').write_text(json.dumps(rows, indent=2))
        (backup / 'rollback.py').write_text(ROLLBACK)
        try:
            for source, target, mode, root in plans:
                if root:
                    subprocess.run(['sudo', 'install', '-D', '-m', format(mode, '04o'), str(source), str(target)], check=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    fd, staged_name = tempfile.mkstemp(dir=target.parent)
                    try:
                        with os.fdopen(fd, 'wb') as stream:
                            stream.write(source.read_bytes())
                        os.chmod(staged_name, mode)
                        os.replace(staged_name, target)
                    finally:
                        if os.path.exists(staged_name):
                            os.unlink(staged_name)
        except Exception:
            subprocess.run(['/usr/bin/python3', str(backup / 'rollback.py')], check=False)
            raise
    refresh = shutil.which('update-desktop-database')
    if refresh:
        subprocess.run([refresh, str(data / 'applications')], check=False)
    print('Installed DevOS PDF Reader. Close old Okular windows normally and reopen your PDF.')
    print('No applications were closed. Backup:', backup)
    print('Rollback: python3 ' + shlex.quote(str(backup / 'rollback.py')))
    print('Temporary plain reader: DEVOS_PDF_UI=off /usr/local/bin/devos-pdf')


if __name__ == '__main__':
    main()
