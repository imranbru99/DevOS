import importlib.util
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5 import QtCore as C, QtWidgets as W
from PyQt5.QtTest import QTest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'components/settings'))
import motion
spec = importlib.util.spec_from_file_location('browser_identity_ui', ROOT/'components/browser/identity.py')
identity = importlib.util.module_from_spec(spec)
spec.loader.exec_module(identity)


class ChoiceDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app = W.QApplication.instance() or W.QApplication(['settings-test'])

    def test_whole_card_selection_and_cancel_do_not_save(self):
        with patch.object(identity, 'load_mode', return_value='windows'), patch.object(identity, 'save_mode') as save:
            dialog = identity.create_dialog()
            dialog.show()
            self.app.processEvents()
            self.assertEqual(dialog.selected(), 'windows')
            card = dialog.cards['macos']
            QTest.mouseClick(card, C.Qt.LeftButton, pos=C.QPoint(20, 20))
            self.assertEqual(dialog.selected(), 'macos')
            self.assertFalse(dialog.cards['windows'].radio.isChecked())
            dialog.reject()
            save.assert_not_called()

    def test_motion_preview_stops_and_off_has_no_timer(self):
        with patch.object(motion, 'selected_mode', return_value='subtle'):
            dialog = motion.create_dialog()
            dialog.preview.play('smooth')
            self.assertEqual(dialog.preview.animation.state(), C.QAbstractAnimation.Running)
            QTest.qWait(350)
            self.assertEqual(dialog.preview.animation.state(), C.QAbstractAnimation.Stopped)
            dialog.preview.play('off')
            self.assertEqual(dialog.preview.animation.state(), C.QAbstractAnimation.Stopped)
            self.assertEqual(dialog.preview.progress, 1.0)
            dialog.reject()


if __name__ == '__main__': unittest.main()
