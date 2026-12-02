#!/usr/bin/env python3
"""DevOS desktop branding policy and read-only visible-label inventory."""
import argparse
import ast
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

UPSTREAM = re.compile(r"\b(?:KDE|Plasma|Kubuntu|Ubuntu)\b")
LEGAL = re.compile(r"copyright|licen[cs]e|author|credits|donat|https?://", re.I)


def disable_donation(config, mode=0o600):
    """Change only the dedicated module's key, preserving other KDED settings."""
    path = Path(config) / 'kded5rc'  # KDED 6 deliberately keeps this config name.
    try:
        text = path.read_text(encoding='utf-8')
    except FileNotFoundError:
        text = ''
    lines = text.splitlines(keepends=True)
    start = next((i for i, line in enumerate(lines) if line.strip() == '[Module-donationmessage]'), None)
    if start is None:
        text = text.rstrip() + '\n\n[Module-donationmessage]\nautoload=false\n'
    else:
        end = next((i for i in range(start + 1, len(lines)) if lines[i].lstrip().startswith('[')), len(lines))
        group = lines[start + 1:end]
        group = [line for line in group if not re.match(r'^\s*autoload(?:\[\$[^]]+\])?\s*=', line)]
        lines[start] = lines[start].rstrip('\r\n') + '\n'
        text = ''.join(lines[:start + 1] + ['autoload=false\n'] + group + lines[end:])
    if path.exists() and text == path.read_text(encoding='utf-8'):
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.devos-branding-', dir=path.parent)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(text)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)
    return True


def unload_donation():
    bus = shutil.which('qdbus6') or shutil.which('qdbus')
    if not bus:
        return False
    try:
        result = subprocess.run([bus, 'org.kde.kded6', '/kded',
                                 'org.kde.kded6.unloadModule', 'donationmessage'],
                                capture_output=True, text=True, timeout=5)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired):
        return False


def audit(root):
    """Candidates are review findings, not proof every upstream name is wrong."""
    rows = []
    bases = ('usr/share/applications', 'usr/local/share/applications',
             'usr/share/xsessions', 'usr/share/wayland-sessions',
             'etc/xdg/autostart', 'usr/share/plasma', 'usr/share/kpackage',
             'usr/lib/x86_64-linux-gnu/qt6/qml/org/kde')
    for base in bases:
        for path in sorted((Path(root) / base).rglob('*')):
            if path.is_symlink() or not path.is_file() or path.suffix not in ('.desktop', '.qml', '.json'):
                continue
            try:
                lines = path.read_text(encoding='utf-8').splitlines()
            except (OSError, UnicodeError):
                continue
            for number, line in enumerate(lines, 1):
                if path.suffix == '.desktop':
                    if not re.match(r'^(Name|GenericName|Comment)(?:\[[^]]+\])?=', line):
                        continue
                elif path.suffix == '.qml':
                    if not re.search(r'\bi18n[cpx]*\(|\b(?:text|title|description)\s*:', line):
                        continue
                elif not re.search(r'"(?:Name|Description)(?:\[[^]]+\])?"\s*:', line):
                    continue
                if UPSTREAM.search(line):
                    rows.append({'path': str(path.relative_to(root)), 'line': number,
                                 'classification': 'upstream-credit-or-link' if LEGAL.search(line) else 'review',
                                 'text': line.strip()[:500]})
    return rows


def audit_components(root):
    rows = []
    ui_calls = {'QLabel', 'QPushButton', 'QCheckBox', 'QRadioButton', 'QAction',
                'setText', 'setToolTip', 'setWindowTitle', 'information', 'warning',
                'critical', 'setPlaceholderText', 'addTab', 'addItem'}
    for path in sorted(Path(root).rglob('*.py')):
        try:
            tree = ast.parse(path.read_text(encoding='utf-8'))
        except (OSError, UnicodeError, SyntaxError):
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, 'attr', '')
            if name not in ui_calls:
                continue
            for arg in node.args:
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and UPSTREAM.search(arg.value):
                    rows.append({'path': str(path.relative_to(root)), 'line': node.lineno,
                                 'classification': 'upstream-credit-or-link' if LEGAL.search(arg.value) else 'review',
                                 'text': arg.value[:500]})
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--apply-user', action='store_true')
    parser.add_argument('--config-dir')
    parser.add_argument('--audit-root')
    parser.add_argument('--audit-components')
    args = parser.parse_args()
    if args.apply_user:
        config = args.config_dir or os.environ.get('XDG_CONFIG_HOME') or str(Path.home()/'.config')
        disable_donation(config)
        live = unload_donation()
        print('Desktop donation requests disabled. ' + ('Module unloaded.' if live else 'Policy applies on next sign-in.'))
    if args.audit_root:
        rows = audit(Path(args.audit_root).resolve())
        print(json.dumps({'scope': 'visible desktop metadata and QML source', 'findings': rows}, indent=2, ensure_ascii=False))
    if args.audit_components:
        print(json.dumps({'scope': 'literal labels in common Python UI calls',
                          'findings': audit_components(args.audit_components)}, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
