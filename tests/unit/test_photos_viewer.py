import hashlib
import importlib.util
import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from PyQt5 import QtCore as C, QtGui as G, QtWidgets as W

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location('devos_photos', ROOT/'components/photos/photos.py')
p = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p)


class PhotosTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls): cls.app = W.QApplication.instance() or W.QApplication([])

    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.image = Path(self.folder.name)/'a picture.png'
        image = G.QImage(2000, 1400, G.QImage.Format_RGB32)
        image.fill(G.QColor('#3579ba'))
        image.save(str(self.image))
        self.window = p.Photos([str(self.image)])
        self.window.resize(900, 700)
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.generation += 1
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()
        self.folder.cleanup()

    def wheel(self, angle=120, pixel=0):
        view = self.window.canvas
        point = view.viewport().rect().center()+C.QPoint(70, 40)
        event = G.QWheelEvent(C.QPointF(point), C.QPointF(point), C.QPoint(0, pixel),
                              C.QPoint(0, angle), C.Qt.NoButton, C.Qt.NoModifier, C.Qt.NoScrollPhase, False)
        self.app.sendEvent(view.viewport(), event)
        return event

    def test_real_viewport_wheel_zooms_both_directions_without_ctrl(self):
        view = self.window.canvas
        view.zoom_to(1.0)
        point = view.viewport().rect().center()+C.QPoint(70, 40)
        before = view.mapToScene(point)
        self.assertTrue(self.wheel().isAccepted())
        self.assertAlmostEqual(view.scale_value(), 1.2)
        after = view.mapToScene(point)
        self.assertLess((after-before).manhattanLength(), 5)
        self.wheel(-120)
        self.assertAlmostEqual(view.scale_value(), 1.0)
        self.wheel(0, 30)
        self.assertGreater(view.scale_value(), 1.0)

    def test_fit_actual_size_limits_and_rotation_preserve_original(self):
        original = hashlib.sha256(self.image.read_bytes()).hexdigest()
        view = self.window.canvas
        self.assertTrue(view.fit_mode)
        self.assertLess(view.scale_value(), 1.0)
        view.zoom_to(1.0)
        self.assertAlmostEqual(view.scale_value(), 1.0)
        view.zoom_to(100)
        self.assertAlmostEqual(view.scale_value(), 32)
        view.zoom_to(0)
        self.assertAlmostEqual(view.scale_value(), .01)
        view.rotate_image()
        self.assertEqual(view.rotation, 90)
        self.assertTrue(view.fit_mode)
        self.assertEqual(original, hashlib.sha256(self.image.read_bytes()).hexdigest())

    def test_navigation_and_unsupported_image_never_edit_previous_file(self):
        second = Path(self.folder.name)/'b.png'
        second.write_bytes(self.image.read_bytes())
        self.window.open_path(self.image.as_uri())
        self.window.step(1)
        self.assertEqual(self.window.current, second)
        broken = Path(self.folder.name)/'broken.png'
        broken.write_bytes(b'not an image')
        self.window.open_path(broken)
        self.assertEqual(self.window.current, broken)
        self.assertTrue(self.window.canvas.picture.pixmap().isNull())
        self.assertFalse(self.window.empty.isHidden())


if __name__ == '__main__': unittest.main()
