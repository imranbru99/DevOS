"""Build a small standalone DevOS patch, or run it from the resulting zipapp."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

COMP = 'usr/local/share/devos/components/'
FILES = {COMP + f: 'components/' + f for f in (
    'features/feature_catalog.py', 'features/features_cli.py', 'features/features_gui.py',
    'apps/apps_manager.py', 'browser/chrome_profiles.py', 'taskman/taskman.py', 'updater/updater.py')}
FILES['usr/local/bin/apps_manager'] = 'components/apps/apps_manager.py'
for f in ('usr/local/sbin/devos-install-cursor', 'usr/local/sbin/devos-install-antigravity-kde',
          'etc/xdg/autostart/devos-chat.desktop', 'etc/systemd/user/devos-agent-endurance.service'):
    FILES[f] = 'build/includes.chroot/' + f


def build():
    root = Path(__file__).resolve().parents[1]
    dest = root / 'out/devos-apps.pyz'
    dest.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(dest, 'w', zipfile.ZIP_DEFLATED) as z:
        z.write(__file__, '__main__.py')
        for target, source in FILES.items():
            z.write(root / source, target)
        z.write(root / 'tools/install-konsole-copy.sh', 'terminal.sh')


def replace(path, data, mode):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as f:
        tmp = Path(f.name)
        try:
            f.write(data)
            f.flush()
            os.fchmod(f.fileno(), mode)
            os.fsync(f.fileno())
            os.replace(tmp, path)
        finally:
            tmp.unlink(missing_ok=True)


def install(z, root):
    import fcntl
    if not (root / 'usr/local/bin/devos-features').is_file():
        sys.exit('Existing DevOS Features installation required.')
    state = root / 'var/lib/DevOS/features'
    state.mkdir(parents=True, exist_ok=True)
    lock = (state / 'features.lock').open('a')
    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if (state / 'state.json').exists() and json.loads((state / 'state.json').read_text()).get('running'):
        sys.exit('Features is busy. Wait for it to finish.')
    backup = Path(tempfile.mkdtemp(prefix='apps-backup-', dir=state))
    changed = []
    print('Backup', backup)
    try:
        payload = {name: z.read(name) for name in FILES}
        choice = root / 'etc/devos/features.conf'
        marker = 'etc/devos/features.d/codeagent.on'
        if choice.is_file() and not (root / marker).exists():
            ids = {item.strip() for line in choice.read_text().splitlines()
                   if not line.startswith('#') for item in line.split(',')}
            if 'codeagent' in ids:
                payload[marker] = b''
        for rel, content in payload.items():
            path = root / rel
            if path.is_symlink():
                if rel == 'usr/local/bin/apps_manager' and path.resolve() == root / (COMP + 'apps/apps_manager.py'):
                    continue
                sys.exit('Unexpected symbolic link ' + str(path))
            old = backup / rel
            if path.exists():
                old.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(path, old)
            mode = 0o755 if rel.startswith(('usr/local/bin/', 'usr/local/sbin/')) else 0o644
            if path.exists() and path.stat().st_mode & 0o111:
                mode = 0o755
            replace(path, content, mode)
            changed.append(rel)
        if root == Path('/'):
            subprocess.run(['/usr/local/bin/devos-features', 'status'], check=True, stdout=subprocess.DEVNULL)
    except BaseException:
        for rel in reversed(changed):
            old = backup / rel
            if old.exists():
                replace(root / rel, old.read_bytes(), old.stat().st_mode & 0o777)
            else:
                (root / rel).unlink()
        raise
    print('DevOS application update installed. No app selection was applied.')


if __name__ == '__main__':
    if not zipfile.is_zipfile(sys.argv[0]):
        build()
    else:
        with zipfile.ZipFile(sys.argv[0]) as bundle:
            for name in [*FILES, 'terminal.sh']:
                data = bundle.read(name)
                if name.endswith('.py') or name.endswith('/apps_manager'):
                    compile(data, name, 'exec')
                elif data.startswith(b'#!'):
                    subprocess.run(['/bin/bash', '-n'], input=data, check=True)
            if sys.argv[1:] == ['--terminal'] and os.geteuid() != 0:
                with tempfile.TemporaryDirectory() as folder:
                    script = Path(folder) / 'terminal.sh'
                    script.write_bytes(bundle.read('terminal.sh'))
                    subprocess.run(['/bin/bash', str(script)], check=True)
            elif sys.argv[1:] == ['--test']:
                with tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    cli = root / 'usr/local/bin/devos-features'
                    cli.parent.mkdir(parents=True)
                    cli.touch()
                    install(bundle, root)
                    assert not (root / 'etc/devos/features.d/codeagent.on').exists()
                    choice = root / 'etc/devos/features.conf'
                    choice.parent.mkdir(parents=True)
                    choice.write_text('chrome,codeagent')
                    install(bundle, root)
                    assert choice.read_text() == 'chrome,codeagent'
                    assert (root / 'etc/devos/features.d/codeagent.on').exists()
                    assert all((root / name).read_bytes() == bundle.read(name) for name in FILES)
                    print('Sandbox test OK')
            elif not sys.argv[1:] and os.geteuid() == 0:
                install(bundle, Path('/'))
            else:
                sys.exit('Use sudo python3 -I devos-apps.pyz or python3 -I devos-apps.pyz --terminal')
