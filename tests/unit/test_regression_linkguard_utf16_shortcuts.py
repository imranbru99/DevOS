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
source = ROOT / 'components/security/linkguard.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_linkguard_utf16_shortcuts', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


@pytest.mark.parametrize('codec', ['utf-16', 'utf-16-be'])
def test_phishing_url_in_unicode_internet_shortcut_is_checked(tmp_path, codec):
    shortcut = tmp_path/'account.url'
    text = '[InternetShortcut]\r\nURL=https://paypal.com.evil.example/login\r\n'
    raw = text.encode(codec)
    if codec == 'utf-16-be': raw = b'\xfe\xff' + raw
    shortcut.write_bytes(raw)
    assert m.inspect_url('https://paypal.com.evil.example/login')['level'] != m.OK
    assert m.inspect_path(str(shortcut))['level'] != m.OK
