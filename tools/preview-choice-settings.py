"""Capture the actual settings cards without changing the user's preferences."""
import importlib.util
import os
from pathlib import Path
import sys
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'components'))
sys.path.insert(0, str(ROOT/'components/settings'))
from PyQt5 import QtWidgets as W
import devos_appearance as appearance
import motion

spec = importlib.util.spec_from_file_location('browser_identity_ui', ROOT/'components/browser/identity.py')
identity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)
app = W.QApplication(['settings-preview'])
mode, destination = sys.argv[1:3]
appearance.current_mode = lambda: mode
appearance.install(app)
for name, module, selected in [('browser', identity, 'windows'), ('motion', motion, 'subtle')]:
    method = 'load_mode' if name == 'browser' else 'selected_mode'
    with patch.object(module, method, return_value=selected): dialog = module.create_dialog()
    dialog.show()
    for _ in range(15): app.processEvents()
    dialog.grab().save(str(Path(destination)/f'{name}-{mode}.png'))
    dialog.close()
