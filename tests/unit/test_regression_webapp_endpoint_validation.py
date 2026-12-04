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
source = ROOT / 'components/appwindow/devos_webapp.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_webapp_endpoint_validation', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_invalid_endpoint_does_not_crash_or_open_socket():
    with patch.object(m.socket, 'create_connection') as connect:
        for url in ('http://localhost:bad/', 'http://localhost:99999/', 'http://localhost:0/', 'http:///'):
            assert m.port_open(url) is False
        connect.assert_not_called()

def test_secure_websocket_uses_tls_port():
    assert m.host_port('wss://localhost/path') == ('localhost', 443)
    assert m.host_port('http://[::1]:8787/') == ('::1', 8787)
