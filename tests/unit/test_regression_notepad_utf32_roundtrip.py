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
source = ROOT / 'components/notepad/notepad.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_notepad_utf32_roundtrip', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('codec,bom', [('utf-32-le', b'\xff\xfe\x00\x00'), ('utf-32-be', b'\x00\x00\xfe\xff')])
def test_utf32_text_and_original_encoding_roundtrip(codec, bom):
    raw = bom + 'Hello বাংলা\r\nSecond line'.encode(codec)
    text, fmt = m.decode_bytes(raw)
    assert text == 'Hello বাংলা\nSecond line'
    assert fmt.encoding == codec
    assert m.encode_text(text, fmt.encoding, fmt.eol) == raw
