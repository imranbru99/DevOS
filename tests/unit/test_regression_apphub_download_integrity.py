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
source = ROOT / 'components/apphub/app_resolver.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_apphub_download_integrity', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_failed_network_request_keeps_existing_destination(tmp_path):
    destination = tmp_path/'installer.deb'
    destination.write_bytes(b'existing download')
    with patch.object(m.urllib.request, 'urlopen', side_effect=OSError('offline')):
        assert m.download_file('https://example.invalid/app', str(destination)) is False
    assert destination.read_bytes() == b'existing download'

def test_short_response_is_not_reported_as_success(tmp_path):
    response = io.BytesIO(b'short')
    response.headers = {'Content-Length': '100'}
    destination = tmp_path/'installer.deb'
    with patch.object(m.urllib.request, 'urlopen', return_value=response):
        assert m.download_file('https://example.invalid/app', str(destination)) is False
    assert not destination.exists()
    assert not list(tmp_path.glob('.devos-download-*'))

def test_complete_download_replaces_destination(tmp_path):
    response = io.BytesIO(b'complete')
    response.headers = {'Content-Length': '8'}
    destination = tmp_path/'app.deb'
    destination.write_bytes(b'old')
    with patch.object(m.urllib.request, 'urlopen', return_value=response):
        assert m.download_file('https://example.invalid/app', str(destination)) is True
    assert destination.read_bytes() == b'complete'
