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
source = ROOT / 'components/ai-agent/antigravity_connection.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_antigravity_ipv6_endpoint', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_bracketed_ipv6_hub_uses_the_real_host():
    with patch('socket.create_connection', return_value=Mock(__enter__=Mock(), __exit__=Mock())) as connect:
        assert m.is_port_alive('[::1]:8787') is True
        assert connect.call_args.args[0] == ('::1', 8787)

def test_hostnames_containing_localhost_are_not_rewritten():
    with patch('socket.create_connection', return_value=Mock(__enter__=Mock(), __exit__=Mock())) as connect:
        assert m.is_port_alive('localhost.example.invalid:8787') is True
        assert connect.call_args.args[0] == ('localhost.example.invalid', 8787)
