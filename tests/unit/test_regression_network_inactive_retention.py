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
source = ROOT / 'components/networkusage/collector.py'
sys.path.insert(0, str(source.parent))
spec = importlib.util.spec_from_file_location('_regression_network_inactive_retention', source)
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_disconnected_adapter_history_obeys_retention(tmp_path):
    file = tmp_path/'usage.json'
    file.write_text(json.dumps({'version': 1, 'ifaces': {
        'old-usb': {'days': {'2020-01-01': {'rx': 10, 'tx': 20}}},
        'recent-usb': {'days': {'2026-12-03': {'rx': 30, 'tx': 40}}}
    }}))
    with patch.object(m, 'read_counters', return_value={}):
        result = m.sample_once(str(file), m.datetime(2026, 12, 4))
    assert 'old-usb' not in result['ifaces']
    assert result['ifaces']['recent-usb']['days']['2026-12-03']['rx'] == 30
