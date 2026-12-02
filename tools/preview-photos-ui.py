"""Capture the actual Qt Photos UI with unchanged repository sample wallpapers."""
import importlib.util
import os
from pathlib import Path
import shutil
import sys
import tempfile

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'components'))
from PyQt5 import QtWidgets as W
import devos_appearance as appearance

spec = importlib.util.spec_from_file_location('photos', ROOT/'components/photos/photos.py')
photos = importlib.util.module_from_spec(spec)
spec.loader.exec_module(photos)
app = W.QApplication([])
mode, output = sys.argv[1:3]
appearance.current_mode = lambda: mode
appearance.install(app)
with tempfile.TemporaryDirectory() as folder:
    sources = list((ROOT/'tools/wallpapers/master_sources').glob('*.jpg'))[:5]
    for i, source in enumerate(sources): shutil.copyfile(source, Path(folder)/f'Landscape {i+1}.jpg')
    window = photos.Photos([str(Path(folder)/'Landscape 1.jpg')])
    window.resize(1180, 800)
    window.show()
    for _ in range(40): app.processEvents()
    window.grab().save(output)
    window.close()
