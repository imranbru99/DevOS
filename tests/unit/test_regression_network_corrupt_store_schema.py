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
spec = importlib.util.spec_from_file_location('_regression_network_corrupt_store_schema', source)
if spec is None:
    from importlib.machinery import SourceFileLoader
    spec = importlib.util.spec_from_loader('_regression_network_corrupt_store_schema', SourceFileLoader('_regression_network_corrupt_store_schema', str(source)))
m = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = m
spec.loader.exec_module(m)


def test_invalid_adapter_shapes_do_not_crash_sampling(tmp_path):
    file = tmp_path/'usage.json'
    file.write_text(json.dumps({'version': 1, 'ifaces': {'bad': None, 'eth0': {'last_rx': [], 'days': {'2026-12-04': {'rx': '12', 'tx': []}}}}}))
    with patch.object(m, 'read_counters', return_value={}):
        result = m.sample_once(str(file), m.datetime(2026, 12, 4))
    assert 'bad' not in result['ifaces']
    assert result['ifaces']['eth0']['days']['2026-12-04'] == {'rx': 12, 'tx': 0}

def test_nonmapping_interface_store_falls_back(tmp_path):
    file = tmp_path/'usage.json'
    file.write_text('{"ifaces": []}')
    assert m.load_store(str(file))['ifaces'] == {}
