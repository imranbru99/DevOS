"""Short DevOS confirm windows use a motion backdrop and stay safe to dismiss."""
import os
from pathlib import Path
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PyQt5 import QtCore, QtWidgets  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "components"))
import devos_dialogs  # noqa: E402


def test_message_box_gets_motion_backdrop(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["dialog-test"])
    devos_dialogs.install(app)
    box = QtWidgets.QMessageBox()
    box.setWindowTitle("Clean selected")
    box.setText("Free 214.7 MB?")
    box.setInformativeText("These files are removed for good.\n\n•  Thumbnail cache")
    clean = box.addButton("Delete selected files", QtWidgets.QMessageBox.DestructiveRole)
    clean.setProperty("devosDestructive", True)
    cancel = box.addButton(QtWidgets.QMessageBox.Cancel)
    box.setDefaultButton(cancel)
    box.show()
    app.processEvents()
    QtWidgets.QApplication.processEvents()
    assert box.property("devosDialogStyled") is True
    backdrop = box.findChild(QtWidgets.QWidget, "devosMotionBackdrop")
    assert backdrop is not None
    assert backdrop.timer.isActive()
    assert backdrop.width() == box.width()
    assert box.width() >= 320
    assert box.minimumHeight() >= 248
    assert "background: transparent" in box.styleSheet()
    assert cancel is box.defaultButton()
    box.hide()
    app.processEvents()
    assert backdrop.timer.isActive() is False


def test_motion_off_keeps_a_still_backdrop(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    folder = tmp_path / "devos"
    folder.mkdir()
    (folder / "motion.ini").write_text("[Motion]\nMode=off\n", encoding="utf-8")
    app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(["dialog-test"])
    devos_dialogs.install(app)
    box = QtWidgets.QMessageBox()
    box.setText("Saved")
    box.show()
    app.processEvents()
    backdrop = box.findChild(QtWidgets.QWidget, "devosMotionBackdrop")
    assert backdrop is not None
    assert backdrop.timer.isActive() is False
    box.hide()
