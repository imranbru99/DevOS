"""Route existing Windows App shortcuts through the reminder companion."""
import os
from pathlib import Path
import re
import tempfile


def ensure_crx_identity(directory, app_id, command='/usr/local/bin/devos-windows-app'):
    """Keep a hidden crx_<app_id> desktop mapping pointing at Windows App's icon.

    Chrome assigns WM_CLASS=crx_<app_id>.Google-chrome when opening a PWA inside
    an already-running Chrome process. Mapping crx_<app_id> directly to
    devos-web-winapp stops Plasma from falling back to google-chrome.desktop.
    """
    if not re.fullmatch(r'[a-p]{32}', app_id or ''):
        return False
    directory = Path(directory)
    target = directory / f'devos-winapp-crx-{app_id}.desktop'
    content = (
        '[Desktop Entry]\n'
        'Type=Application\n'
        'Name=Windows App\n'
        'GenericName=Microsoft Cloud PC\n'
        'Comment=Windows 365, Azure Virtual Desktop and remote apps\n'
        f'Exec={command}\n'
        'Icon=devos-web-winapp\n'
        f'StartupWMClass=crx_{app_id}\n'
        'Terminal=false\n'
        'NoDisplay=true\n'
        'Categories=Network;Office;\n'
        'X-DevOS-WebApp=true\n'
        'X-DevOS-WindowsAppIdentity=true\n'
    )
    try:
        if target.is_file() and target.read_text(encoding='utf-8', errors='replace') == content:
            return False
        fd, temporary = tempfile.mkstemp(prefix='.devos-winapp-id-', dir=directory)
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                handle.write(content)
            os.chmod(temporary, 0o644)
            os.replace(temporary, target)
        finally:
            if os.path.exists(temporary):
                os.unlink(temporary)
        return True
    except OSError:
        return False


def integrate(directory, command='/usr/local/bin/devos-windows-app'):
    directory = Path(directory)
    if not directory.is_dir():
        return 0
    changed = 0
    for path in directory.glob('chrome-*.desktop'):
        # Chrome permits arbitrary profile names (e.g. DevOS-Recovery), so
        # handle all profile-specific launchers for the known PWA app ID.
        match = re.fullmatch(r'chrome-([a-p]{32})-(.+)\.desktop', path.name)
        if not match or path.is_symlink():
            continue
        try:
            info = path.stat()
            if info.st_uid != os.getuid() or info.st_size > 65536:
                continue
            text = path.read_text()
            lines = text.splitlines()
            start = lines.index('[Desktop Entry]') + 1
            end = next((i for i in range(start, len(lines)) if lines[i].startswith('[')), len(lines))
            values = dict(line.split('=', 1) for line in lines[start:end] if '=' in line and not line.startswith('#'))
            name = values.get('Name', '').strip().lower()
            exec_line = values.get('Exec', '').lower()
            is_windows_app = (
                name == 'windows app'
                or name.startswith('http://windows.cloud.microsoft')
                or name.startswith('https://windows.cloud.microsoft')
                or 'windows.cloud.microsoft' in exec_line
            )
            if not is_windows_app:
                continue
            ensure_crx_identity(directory, match[1], command)
            if values.get('X-DevOS-Cloud-Companion') == 'true' and values.get('Exec') == command and 'StartupWMClass' not in values:
                continue
            if values.get('X-DevOS-Cloud-Companion') != 'true' and '--app-id=' + match[1] not in values.get('Exec', '') and 'windows.cloud.microsoft' not in exec_line:
                continue
            body = [line for line in lines[start:end] if not line.startswith(('Exec=', 'NoDisplay=', 'X-DevOS-Cloud-Companion=', 'StartupWMClass='))]
            body += ['Exec=' + command, 'NoDisplay=true', 'X-DevOS-Cloud-Companion=true']
            fd, temporary = tempfile.mkstemp(prefix='.devos-cloudpc-', dir=directory)
            try:
                with os.fdopen(fd, 'w') as handle:
                    handle.write('\n'.join(lines[:start] + body + lines[end:]) + '\n')
                os.chmod(temporary, info.st_mode & 0o777)
                os.replace(temporary, path)
            finally:
                if os.path.exists(temporary): os.unlink(temporary)
            changed += 1
        except (OSError, UnicodeError, ValueError):
            continue
    return changed


def restore_companion(directory, system_entry=Path('/usr/local/share/applications/devos-web-winapp.desktop')):
    """Remove only our historical hidden stub when the companion is enabled."""
    path = Path(directory)/'devos-web-winapp.desktop'
    try:
        if path.is_symlink() or path.stat().st_uid != os.getuid():
            return False
        if 'Exec=/usr/local/bin/devos-windows-app\n' not in Path(system_entry).read_text():
            return False
        if path.read_text().strip() != '[Desktop Entry]\nType=Application\nHidden=true\nX-DevOS-Hidden=true':
            return False
        path.unlink()
        return True
    except OSError:
        return False


if __name__ == '__main__':
    directory = Path(os.environ.get('XDG_DATA_HOME', Path.home()/'.local/share'))/'applications'
    entry = Path('/usr/local/share/applications/devos-web-winapp.desktop')
    try:
        enabled = 'Exec=/usr/local/bin/devos-windows-app\n' in entry.read_text()
    except OSError:
        enabled = False
    if enabled:
        restore_companion(directory)
        integrate(directory)
