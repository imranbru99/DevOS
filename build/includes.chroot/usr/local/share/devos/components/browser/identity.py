#!/usr/bin/env python3
"""Opt-in browser User-Agent compatibility; not OS or fingerprint concealment."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile

MODES = {'default': 'Default (Linux)', 'windows': 'Windows compatibility', 'macos': 'macOS compatibility'}
SYSTEM_CONFIG = Path('/etc/devos/browser-identity.json')


def user_config():
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')/'devos/browser-identity.json'


def load_mode(paths=None):
    for path in paths if paths is not None else (user_config(), SYSTEM_CONFIG):
        try:
            value = json.loads(Path(path).read_text(encoding='utf-8'))
            mode = value.get('mode') if isinstance(value, dict) else None
            if isinstance(mode, str) and mode in MODES: return mode
        except (OSError, ValueError):
            continue
    return 'default'


def save_mode(mode, path=None, system=False):
    if not isinstance(mode, str) or mode not in MODES: raise ValueError('Unknown browser identity')
    path = Path(path or (SYSTEM_CONFIG if system else user_config()))
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(prefix='.browser-identity-', dir=path.parent)
    try:
        os.fchmod(fd, 0o644 if system else 0o600)
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            json.dump({'mode': mode}, handle)
            handle.write('\n')
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def user_agent(original, mode):
    platform = {'windows': 'Windows NT 10.0; Win64; x64', 'macos': 'Macintosh; Intel Mac OS X 10_15_7'}.get(mode)
    if not platform: return original
    return re.sub(r'\([^)]*\)', '('+platform+')', original, count=1)


def apply_profile(profile, mode=None):
    mode = mode or load_mode()
    if mode == 'default': return {'mode': mode, 'client_hints': 'native'}
    profile.setHttpUserAgent(user_agent(profile.httpUserAgent(), mode))
    supported = hasattr(profile, 'clientHints')
    if supported:
        hints = profile.clientHints()
        hints.setPlatform('Windows' if mode == 'windows' else 'macOS')
        hints.setPlatformVersion('10.0.0' if mode == 'windows' else '10.15.7')
        hints.setIsMobile(False)
        hints.setIsWow64(False)
        hints.setArch('x86')
        hints.setBitness('64')
    return {'mode': mode, 'client_hints': 'configured' if supported else 'unsupported on this Qt version'}


def chrome_flags(mode=None, version=None):
    mode = mode or load_mode()
    if mode == 'default': return []
    if version is None:
        try:
            proc = subprocess.run(['/opt/google/chrome/chrome', '--version'], text=True,
                                  capture_output=True, timeout=5, check=False)
            match = re.search(r'\b(\d+\.\d+\.\d+\.\d+)\b', proc.stdout)
            if proc.returncode or not match: return []
            version = match.group(1)
        except (OSError, subprocess.TimeoutExpired): return []
    if not re.fullmatch(r'\d+\.\d+\.\d+\.\d+', version): return []
    # Match modern Chrome's reduced UA format; don't expose extra patch data.
    reduced = version.split('.')[0]+'.0.0.0'
    original = f'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/{reduced} Safari/537.36'
    return ['--user-agent='+user_agent(original, mode)]


def configure_gui():
    from PyQt5 import QtWidgets as W
    app = W.QApplication.instance() or W.QApplication([])
    try:
        import sys
        sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
        from devos_appearance import install
        install(app)
    except ImportError: pass
    dialog = W.QDialog()
    dialog.setWindowTitle('Browser compatibility identity')
    dialog.resize(540, 300)
    layout = W.QVBoxLayout(dialog)
    heading = W.QLabel('How should your browser identify itself?')
    heading.setStyleSheet('font-size:18px; font-weight:600;')
    layout.addWidget(heading)
    combo = W.QComboBox()
    for key, label in MODES.items(): combo.addItem(label, key)
    combo.setCurrentIndex(combo.findData(load_mode()))
    layout.addWidget(combo)
    note = W.QLabel('DevOS Browser adjusts its User-Agent and Client Hints when supported. '
                   'Chrome launched through DevOS changes its User-Agent only; other platform signals may still identify Linux. '
                   'This does not change your OS or guarantee anonymity. Save browser work and fully exit/reopen browsers to apply.')
    note.setWordWrap(True)
    layout.addWidget(note)
    buttons = W.QDialogButtonBox(W.QDialogButtonBox.Save | W.QDialogButtonBox.Cancel)
    buttons.accepted.connect(dialog.accept)
    buttons.rejected.connect(dialog.reject)
    layout.addWidget(buttons)
    if dialog.exec_() == W.QDialog.Accepted: save_mode(combo.currentData())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', nargs='?', choices=MODES)
    parser.add_argument('--gui', action='store_true')
    parser.add_argument('--chrome-flags', action='store_true')
    parser.add_argument('--apply-installer', type=Path)
    args = parser.parse_args()
    if args.apply_installer:
        values = json.loads(args.apply_installer.read_text(encoding='utf-8'))
        mode = values.get('packagechooser_browseridentity') or 'default'
        save_mode(mode, system=True)
    elif args.gui: configure_gui()
    elif args.chrome_flags:
        for flag in chrome_flags(): print(flag)
    elif args.mode:
        save_mode(args.mode)
        print('Saved:', MODES[args.mode], '— fully exit and reopen browsers to apply.')
    else:
        print(json.dumps({'mode': load_mode(), 'chrome': 'User-Agent only',
                          'notice': 'Other platform signals may still identify Linux.'}, indent=2))


if __name__ == '__main__': main()
