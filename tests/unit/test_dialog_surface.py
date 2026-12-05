import os
import sys
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'components'))
from PyQt5 import QtCore as C, QtWidgets as W
from dialog_surface import decorate, motion_mode
from devos_appearance import install


def test_motion_off_and_hide_stop_background_animation(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    app = W.QApplication.instance() or W.QApplication([])
    dialog = W.QDialog()
    dialog.show()
    decorate(dialog, 'light', opening=True)
    surface = dialog._devos_dialog_surface
    assert surface.animation.state() == C.QAbstractAnimation.Stopped
    assert surface.testAttribute(C.Qt.WA_TransparentForMouseEvents)
    config = tmp_path / 'devos/motion.ini'
    config.parent.mkdir()
    config.write_text('[Motion]\nMode=smooth\n')
    decorate(dialog, 'dark', opening=True)
    assert surface.animation.state() == C.QAbstractAnimation.Running
    dialog.hide()
    assert surface.animation.state() == C.QAbstractAnimation.Stopped
    assert app is not None


def test_shared_confirm_keeps_buttons_and_default_action(tmp_path, monkeypatch):
    monkeypatch.setenv('DEVOS_EXPERIMENTAL_DIALOG_UI', '1')
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    app = W.QApplication.instance() or W.QApplication([])
    appearance = install(app)
    box = W.QMessageBox(W.QMessageBox.Question, 'Save changes?', 'Save before closing?',
                         W.QMessageBox.Save | W.QMessageBox.Discard | W.QMessageBox.Cancel)
    box.setDefaultButton(W.QMessageBox.Save)
    box.show()
    app.processEvents()
    surface = box._devos_dialog_surface
    assert box.defaultButton() is box.button(W.QMessageBox.Save)
    assert len(box.buttons()) == 3
    box.resize(560, 240)
    app.processEvents()
    assert surface.size() == box.size()
    decorate(box, 'dark')
    assert surface.mode == 'dark'
    box.button(W.QMessageBox.Cancel).click()
    assert box.result() == W.QMessageBox.Cancel
    assert not box.isVisible()


def test_invalid_motion_config_falls_back_to_static(tmp_path, monkeypatch):
    monkeypatch.setenv('XDG_CONFIG_HOME', str(tmp_path))
    (tmp_path / 'devos').mkdir()
    (tmp_path / 'devos/motion.ini').write_text('not an ini file')
    assert motion_mode() == 'off'


def test_regular_dialog_does_not_load_experimental_dependency(monkeypatch):
    monkeypatch.delenv('DEVOS_EXPERIMENTAL_DIALOG_UI', raising=False)
    monkeypatch.setitem(sys.modules, 'dialog_surface', None)
    app = W.QApplication.instance() or W.QApplication([])
    install(app)
    box = W.QMessageBox(W.QMessageBox.Information, 'Ready', 'Standard dialog')
    box.show()
    app.processEvents()
    assert not hasattr(box, '_devos_dialog_surface')
    box.close()


def test_decoration_exception_does_not_escape_event_filter(monkeypatch):
    from types import SimpleNamespace
    from unittest.mock import Mock
    monkeypatch.setenv('DEVOS_EXPERIMENTAL_DIALOG_UI', '1')
    feature = SimpleNamespace(dialog_controls=lambda _: '', decorate=Mock(side_effect=RuntimeError('fixture')))
    monkeypatch.setitem(sys.modules, 'dialog_surface', feature)
    app = W.QApplication.instance() or W.QApplication([])
    install(app)
    box = W.QMessageBox(W.QMessageBox.Information, 'Ready', 'Still opens')
    box.show()
    app.processEvents()
    assert box.isVisible()
    assert box.property('_devosDialogFailed')
    box.close()
