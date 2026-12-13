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
source = ROOT / 'components/dashboard/dashboard_server.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_dashboard_ipv6_links', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_ipv6_dashboard_link_is_a_valid_url():
    assert m.dashboard_url('::1', 7070) == 'http://[::1]:7070/'
    assert m.dashboard_url('[::1]', 7070) == 'http://[::1]:7070/'

def test_health_check_uses_the_same_ipv6_authority():
    response = io.BytesIO(json.dumps({'app': m.SERVICE_NAME}).encode())
    with patch.object(m, 'tcp_open', return_value=True), patch.object(m.urllib.request, 'urlopen', return_value=response) as open_url:
        assert m.dashboard_state('::1', 7070) is True
    assert open_url.call_args.args[0].full_url == 'http://[::1]:7070/api/ping'
