import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from unittest.mock import Mock, patch
import pytest
ROOT = Path(__file__).resolve().parents[2]
source = ROOT / 'components/assistant/vision.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_vision_transparent_downscale', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_vision_transparent_downscale', SourceFileLoader('_regression_vision_transparent_downscale', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_transparent_black_content_is_not_saved_on_black_background(tmp_path):
    from PyQt5.QtGui import QImage, QPainter, QColor
    source = QImage(2048, 80, QImage.Format_ARGB32)
    source.fill(QColor('transparent'))
    painter = QPainter(source)
    painter.fillRect(0, 0, 200, 80, QColor('black'))
    painter.end()
    file = tmp_path/'document.png'
    assert source.save(str(file), 'PNG')
    output = m.downscaled_copy(str(file))
    assert output
    try:
        image = QImage(output)
        assert image.pixelColor(900, 20).red() > 230
        assert image.pixelColor(25, 20).red() < 40
    finally:
        os.unlink(output)
