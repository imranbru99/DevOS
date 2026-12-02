"""Render the code-native SVG into the icon sizes used by Plasma."""
import sys
from pathlib import Path
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPainter
from PyQt5.QtSvg import QSvgRenderer

source, target = map(Path, sys.argv[1:3])
renderer = QSvgRenderer(str(source))
if not renderer.isValid():
    raise SystemExit("Invalid SVG")
target.mkdir(parents=True, exist_ok=True)
for size in (48, 128, 256):
    image = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    image.fill(Qt.transparent)
    painter = QPainter(image)
    renderer.render(painter)
    painter.end()
    if not image.save(str(target / f"devos-code-editor-{size}.png")):
        raise SystemExit("Could not write rendered icon")
