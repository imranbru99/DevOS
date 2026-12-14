#!/usr/bin/env python3
"""User-selectable native KWin motion, without restarting the compositor."""
import argparse
import configparser
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

MODES = {'off': 'Off', 'subtle': 'Subtle', 'smooth': 'Smooth'}
FACTORS = {'off': '0', 'subtle': '0.6', 'smooth': '1.0'}
EFFECTS = ('scale', 'squash', 'maximize', 'slidingpopups')


def config_home():
    return Path(os.environ.get('XDG_CONFIG_HOME') or Path.home()/'.config')


def update_ini(path, values):
    path = Path(path)
    text = path.read_text(encoding='utf-8') if path.exists() else ''
    for section, entries in values.items():
        lines = text.splitlines(keepends=True)
        start = next((i for i, line in enumerate(lines) if line.strip() == '['+section+']'), None)
        if start is None:
            text = text.rstrip()+'\n\n['+section+']\n'+''.join(key+'='+value+'\n' for key, value in entries.items())
            continue
        end = next((i for i in range(start+1, len(lines)) if lines[i].lstrip().startswith('[')), len(lines))
        lines[start] = lines[start].rstrip('\r\n')+'\n'
        block = [line for line in lines[start+1:end] if line.partition('=')[0].strip() not in entries]
        if block and not block[-1].endswith(('\n', '\r')):
            block[-1] += '\n'
        text = ''.join(lines[:start+1]+block+[key+'='+value+'\n' for key, value in entries.items()]+lines[end:])
    path.parent.mkdir(parents=True, exist_ok=True)
    backup = path.with_name(path.name+'.before-devos-motion')
    if path.exists() and not backup.exists(): shutil.copy2(path, backup)
    fd, temporary = tempfile.mkstemp(prefix='.devos-motion-', dir=path.parent)
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as handle:
            handle.write(text); handle.flush(); os.fsync(handle.fileno())
        os.replace(temporary, path)
    finally:
        if os.path.exists(temporary): os.unlink(temporary)


def selected_mode(folder=None):
    try:
        parser = configparser.ConfigParser(interpolation=None, strict=False)
        parser.read(Path(folder or config_home())/'devos/motion.ini')
        mode = parser.get('Motion', 'Mode', fallback='off')
        return mode if mode in MODES else 'off'
    except (OSError, configparser.Error): return 'off'


def notify_compositor():
    bus = shutil.which('qdbus6') or shutil.which('qdbus')
    if not bus: return False
    try:
        result = subprocess.run([bus, 'org.kde.KWin', '/KWin', 'org.kde.KWin.reconfigure'],
                                capture_output=True, text=True, timeout=5, check=False)
        return result.returncode == 0
    except (OSError, subprocess.TimeoutExpired): return False


def apply_mode(mode, folder=None, notify=True):
    if mode not in MODES: raise ValueError('Choose off, subtle or smooth.')
    folder = Path(folder or config_home())
    enabled = 'false' if mode == 'off' else 'true'
    plugins = {name+'Enabled': enabled for name in EFFECTS}
    # Prevent two mutually-exclusive opening effects from fighting each other.
    plugins.update({'fadeEnabled': 'false', 'glideEnabled': 'false',
                    'kwin4_effect_fadeEnabled': 'false', 'kwin4_effect_scaleEnabled': enabled})
    update_ini(folder/'kwinrc', {'Plugins': plugins, 'KDE': {'AnimationDurationFactor': FACTORS[mode]}})
    update_ini(folder/'devos/motion.ini', {'Motion': {'Mode': mode}})
    live = notify_compositor() if notify else False
    return {'mode': mode, 'reconfigured': live,
            'message': 'Saved. Desktop reconfiguration requested; effects depend on compositor support.' if live
                       else 'Saved. Effects will apply at the next sign-in with a supported desktop compositor.'}


def create_dialog():
    from PyQt5 import QtWidgets as W
    from settings_ui import ChoiceDialog
    from motion_preview import MotionPreview
    current = selected_mode()
    dialog = ChoiceDialog('Motion', 'Desktop appearance', 'Give windows a smooth, natural transition.',
                          [('off', 'Off', 'Instant changes. Choose this for reduced motion or the least graphics work.', '—'),
                           ('subtle', 'Subtle', 'Short, gentle opening, closing and minimize transitions.', '›'),
                           ('smooth', 'Smooth', 'More visible scale, minimize and maximize transitions.', '≈')],
                          current,
                          'Uses native desktop effects when supported. Does not animate every page inside third-party apps. '
                          'No blur, fire or wobble effects are added.', 'Apply motion')
    dialog.resize(620, 690)
    preview = MotionPreview()
    dialog.extra.addWidget(preview)
    dialog.preview = preview
    preview.mode = current
    for key, card in dialog.cards.items():
        card.radio.toggled.connect(lambda checked, key=key: preview.play(key) if checked else None)
    replay = W.QPushButton('Preview transition')
    replay.clicked.connect(lambda: preview.play(dialog.selected()))
    dialog.extra.addWidget(replay)
    return dialog


def configure_gui():
    import sys
    from PyQt5 import QtWidgets as W
    from PyQt5.QtGui import QIcon
    app = W.QApplication.instance() or W.QApplication([])
    app.setApplicationName('devos-motion')
    app.setApplicationDisplayName('Motion')
    app.setDesktopFileName('devos-motion')
    app.setWindowIcon(QIcon.fromTheme('devos-settings'))
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    try:
        from devos_appearance import install
        install(app)
    except ImportError: pass
    dialog = create_dialog()
    if dialog.exec_() == W.QDialog.Accepted:
        try:
            result = apply_mode(dialog.selected())
            W.QMessageBox.information(None, 'Motion saved', result['message'])
        except OSError as exc: W.QMessageBox.warning(None, 'Cannot save motion', str(exc))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('mode', nargs='?', choices=MODES)
    parser.add_argument('--gui', action='store_true')
    args = parser.parse_args()
    if args.gui: configure_gui()
    elif args.mode: print(apply_mode(args.mode)['message'])
    else: print(selected_mode())


if __name__ == '__main__': main()
