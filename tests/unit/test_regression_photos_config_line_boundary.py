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
source = ROOT / 'components/photos/defaults.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_photos_config_line_boundary', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_existing_mime_setting_survives_append_without_newline():
    before = '[Default Applications]\ntext/plain=editor.desktop;'
    after = m.set_entry(before, 'Default Applications', 'image/png', 'devos-photos.desktop;')
    parsed = m.read_config(after)
    assert parsed.get('Default Applications', 'text/plain') == 'editor.desktop;'
    assert parsed.get('Default Applications', 'image/png') == 'devos-photos.desktop;'
